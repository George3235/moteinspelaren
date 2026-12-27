"""Turn a meeting's audio tracks into one transcript with timestamps.

whisper.cpp (whisper-cli.exe) does the work, one track at a time, with Silero
VAD so silence is skipped. The Vulkan build is tried first when the computer
has a graphics card; if it fails, the CPU build takes over.
"""

import json
import logging
import os
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from moteinspelaren import (
    children,
    downloads,
    filters,
    hardware,
    meetings,
    paths,
    runtime,
)
from moteinspelaren.recording import TRACK_FILES
from moteinspelaren.tiers import Tier

log = logging.getLogger(__name__)

STEP = "transkribering"
TRANSCRIPT = "transkript.json"
LATER_STEPS = {"talare", "dokument"}  # diarize.STEP, summarize.STEP; they import us
MODEL_FOR_TIER = {
    Tier.LATT: "kb-whisper-small-q5_0",
    Tier.MELLAN: "kb-whisper-large-q5_0",
    Tier.STARK: "kb-whisper-large",
}
Progress = Callable[[str, int], None]  # (track, percent)


class TranscribeError(Exception):
    """A problem the user can fix, with a message in Swedish."""


@dataclass
class Segment:
    start_s: float
    end_s: float
    track: str  # "mic" or "system"
    text: str

    def to_json(self) -> dict:
        return {
            "start_s": self.start_s,
            "slut_s": self.end_s,
            "spar": self.track,
            "text": self.text,
        }


def whisper_exe(gpu: bool) -> Path:
    folder = downloads.installed_path(f"whisper-{'vulkan' if gpu else 'cpu'}").with_suffix("")
    exe = folder / "whisper-cli.exe"
    if not exe.exists():
        raise TranscribeError("whisper.cpp saknas. Öppna Inställningar och tryck på Ladda ner.")
    runtime.place_beside(exe)
    return exe


def model_path(tier: Tier) -> Path:
    path = downloads.installed_path(MODEL_FOR_TIER[tier])
    if not path.exists():
        raise TranscribeError("Modellen saknas. Öppna Inställningar och tryck på Ladda ner.")
    return path


def run_whisper(exe: Path, model: Path, wav: Path, out: Path, progress) -> bool:
    """Run whisper-cli on one track and write its JSON to `out`. True if it worked.

    whisper-cli reads its arguments in the Windows ANSI code page, not UTF-8. So it
    runs inside the data folder with relative paths (our own ASCII names), which
    works even when the user's name has letters outside that code page.

    No --prompt: with any prompt KB-Whisper writes one line per 30 s window
    instead of one per sentence, which ruins the timestamps.
    """
    root = paths.data_dir()

    def rel(path: Path) -> str:
        return os.path.relpath(path, root)

    args = [str(exe), "-m", rel(model), "-l", "sv", "-f", rel(wav)]
    args += ["--vad", "-vm", rel(downloads.installed_path("silero-vad"))]
    args += ["-t", str(min(os.cpu_count() or 4, 8))]
    args += ["-ojf", "-of", rel(out.with_suffix("")), "-np", "-pp"]  # -ojf: token times
    # stdout carries the transcript text, so it is thrown away and never logged.
    try:
        process = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
            cwd=root,
        )
    except OSError as error:  # e.g. stopped by an antivirus program
        log.warning("whisper-cli did not start (%s)", type(error).__name__)
        if children.blocked(error):
            raise TranscribeError(children.BLOCKED) from None
        return False
    children.end_with_app(process)
    try:
        for line in process.stderr:
            if match := re.search(r"progress = (\d+)%", line):
                progress(int(match.group(1)))
        process.wait()
    except BaseException:
        # Without a console whisper never sees Ctrl+C; left running it would write
        # its JSON (with transcript text) after we cleaned up.
        process.kill()
        process.wait()
        raise
    if process.returncode != 0:
        # Only the exit code: whisper's own messages can contain paths with the user's name.
        log.warning("whisper-cli exited with code %s", process.returncode)
        if children.blocked(process.returncode):
            raise TranscribeError(children.BLOCKED)
    return process.returncode == 0 and out.exists()


def read_segments(path: Path, track: str) -> list[Segment]:
    # whisper can cut å, ä or ö in half at a segment border; one bad byte must not
    # throw away an hour of work.
    try:
        data = json.loads(path.read_text("utf-8", errors="replace"))
        return [
            Segment(
                start_s=_start_s(item),
                end_s=item["offsets"]["to"] / 1000,
                track=track,
                text=item["text"].strip(),
            )
            for item in data["transcription"]
        ]
    except (ValueError, KeyError, TypeError):
        raise TranscribeError("Whisper gav ett svar som inte gick att läsa. Försök igen.") from None


def _start_s(item: dict) -> float:
    """When the line really starts.

    With --vad, whisper.cpp 1.9.6 gives a line that follows a long silence the
    start time of the line before it (the silence is counted as speech), while
    the end time is right. The words' own times are on the audio without
    silence, so their span tells how long the line is: start = end - span.
    Checked against known positions: within 0.5 s.
    """
    start, end = item["offsets"]["from"] / 1000, item["offsets"]["to"] / 1000
    words = [t for t in item.get("tokens", []) if not t["text"].startswith(("[_", "<|"))]
    if not words:
        return start
    span = (words[-1]["offsets"]["to"] - words[0]["offsets"]["from"]) / 1000
    return max(start, end - span)


def transcribe_meeting(
    folder: Path,
    tier: Tier,
    gpu: bool,
    progress: Progress = lambda track, percent: None,
    run=run_whisper,
) -> list[Segment]:
    """Transcribe every track, filter, merge in time order and save transkript.json."""
    if meetings.read_meta(folder).get("status") == "spelar in":
        raise TranscribeError("Mötet spelas in just nu. Stoppa inspelningen först.")
    model = model_path(tier)
    _remove_leftovers(folder)
    meetings.set_step(folder, STEP, "pågår")
    try:
        segments = []
        for track, name in TRACK_FILES.items():
            if (folder / name).exists():
                segments += _transcribe_track(folder / name, track, model, gpu, progress, run)
        segments = filters.drop_echo(filters.drop_hallucinations(segments))
        segments.sort(key=lambda s: s.start_s)
        _save(folder, MODEL_FOR_TIER[tier], segments)
    except BaseException:
        meetings.set_step(folder, STEP, "misslyckades")
        raise
    meetings.set_step(folder, STEP, "klar")
    meta = meetings.read_meta(folder)
    for step in LATER_STEPS & meta.get("steg", {}).keys():
        meta["steg"][step] = "väntar"  # a new transcript has no speakers or documents yet
    meetings.write_meta(folder, meta)
    return segments


def _transcribe_track(wav, track, model, gpu, progress, run) -> list[Segment]:
    out = wav.with_name(f"{track}.whisper.json")

    def report(percent: int) -> None:
        progress(track, percent)

    try:
        if gpu:
            try:
                gpu = run(whisper_exe(True), model, wav, out, report)
            except TranscribeError:  # the Vulkan build isn't installed
                gpu = False
            if not gpu:
                hardware.gpu_failed.set()
                log.warning("Vulkan build failed on track %s; falling back to CPU", track)
        if not gpu and not run(whisper_exe(False), model, wav, out, report):
            raise TranscribeError(f"Transkriberingen misslyckades. {downloads.TRY_THIS}")
        return read_segments(out, track)
    finally:
        out.unlink(missing_ok=True)  # holds transcript text; transkript.json is the only copy


def _remove_leftovers(folder: Path) -> None:
    """Text files a crash may have left behind; transkript.json must be the only copy."""
    for path in [*folder.glob("*.whisper.json"), folder / (TRANSCRIPT + ".tmp")]:
        path.unlink(missing_ok=True)


def _save(folder: Path, model: str, segments: list[Segment]) -> None:
    write_transcript(folder, {"modell": model, "segment": [s.to_json() for s in segments]})


def read_transcript(folder: Path) -> dict:
    path = folder / TRANSCRIPT
    if not path.exists():
        raise TranscribeError("Mötet har inget transkript än.")
    try:
        return json.loads(path.read_text("utf-8"))
    except ValueError:  # its text can quote the transcript, so it isn't kept
        raise TranscribeError("Transkriptet går inte att läsa. Filen är skadad.") from None


def write_transcript(folder: Path, data: dict) -> None:
    # Write to a temp file first so a crash never leaves half a transcript.
    temp = folder / (TRANSCRIPT + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    temp.replace(folder / TRANSCRIPT)
