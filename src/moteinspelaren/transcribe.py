"""Turn a meeting's audio tracks into one transcript, transkript.json.

speech.py does the listening, one track at a time. The graphics card is tried
first when the computer has one; if that fails the processor does the work.
"""

import json
import logging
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
    speech,
)
from moteinspelaren.recording import TRACK_FILES
from moteinspelaren.tiers import Tier

log = logging.getLogger(__name__)

STEP = "transkribering"
TRANSCRIPT = "transkript.json"
LATER_STEPS = {"talare", "dokument"}  # diarize.STEP, summarize.STEP; they import us
MODEL_FOR_TIER = {
    Tier.LATT: "kb-whisper-small",
    Tier.MELLAN: "kb-whisper-large",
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


def model_path(tier: Tier) -> Path:
    """The model's folder, once all its files and the speech detector are there."""
    name = MODEL_FOR_TIER[tier]
    folder = paths.models_dir() / name
    needed = [
        paths.data_dir() / f.path
        for f in downloads.load_manifest()
        if f.id == "silero-vad" or f.id.startswith(name)
    ]
    if not all(path.exists() for path in needed):
        raise TranscribeError("Modellen saknas. Öppna Inställningar och tryck på Ladda ner.")
    return folder


def load_recognizer(model: Path, gpu: bool) -> speech.Recognizer:
    return speech.Recognizer(model, downloads.installed_path("silero-vad"), gpu)


def transcribe_meeting(
    folder: Path,
    tier: Tier,
    gpu: bool,
    progress: Progress = lambda track, percent: None,
    load=load_recognizer,
) -> list[Segment]:
    """Transcribe every track, filter, merge in time order and save transkript.json."""
    if meetings.read_meta(folder).get("status") == "spelar in":
        raise TranscribeError("Mötet spelas in just nu. Stoppa inspelningen först.")
    model = model_path(tier)
    _remove_leftovers(folder)
    meetings.set_step(folder, STEP, "pågår")
    try:
        segments = []
        listener = _Listener(model, gpu, load)
        for track, name in TRACK_FILES.items():
            if (folder / name).exists():
                segments += listener.segments(folder / name, track, progress)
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


class _Listener:
    """The speech model, loaded once for both tracks."""

    def __init__(self, model: Path, gpu: bool, load):
        self.model, self.gpu, self.load = model, gpu, load
        self.recognizer = None

    def segments(self, wav: Path, track: str, progress: Progress) -> list[Segment]:
        def report(percent: int) -> None:
            progress(track, percent)

        while True:
            try:
                if self.recognizer is None:
                    self.recognizer = self.load(self.model, self.gpu)
                lines = self.recognizer.transcribe(wav, report)
                return [Segment(start, end, track, text) for start, end, text in lines]
            except Exception as error:  # ONNX Runtime raises many kinds
                # Only the kind of error: its message can quote what was being read.
                log.warning("speech to text failed on track %s (%s)", track, type(error).__name__)
                # A part of the app that will not load. Windows words that in its own
                # language, so the kind of error is all there is to go on.
                if isinstance(error, ImportError) or (
                    isinstance(error, OSError) and children.blocked(error)
                ):
                    raise TranscribeError(children.BLOCKED) from None
                # A bad file or too little memory is no fault of the graphics card.
                if not self.gpu or isinstance(error, MemoryError | ValueError | OSError):
                    message = f"Transkriberingen misslyckades. {downloads.TRY_THIS}"
                    raise TranscribeError(message) from None
                self.gpu, self.recognizer = False, None
                hardware.gpu_failed.set()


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
