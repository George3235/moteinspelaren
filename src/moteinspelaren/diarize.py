"""Find out who speaks when, and put a speaker on every transcript line.

sherpa-onnx does the work on the CPU: pyannote segmentation finds where speech
changes, CAM++ voice fingerprints are clustered into speakers. Each track is
done on its own, because the two tracks never hold the same person (apart
from echo, which the transcript filter already removed).
"""

import logging
import os
import re
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from moteinspelaren import downloads, meetings, transcribe
from moteinspelaren.recording import TRACK_FILES

log = logging.getLogger(__name__)

STEP = "talare"
YOU = "Du"
# Cosine distance at which two voices count as different people. Tested on a
# Riksdag debate: 0.5 split five people into eleven speakers, 0.7 into seven.
THRESHOLD = 0.7
Progress = Callable[[str, int], None]  # (track, percent)
_NAME = r"([A-ZÅÄÖ][\w-]+(?:\s+[A-ZÅÄÖ][\w-]*\.?)?)"
# Greetings that may come before a name at the start of a sentence: "Hej, det här är Anna".
_GREETING = r"(?i:(?:hej|hejsan|hallå|tjena|tja|god kväll|godkväll|okej|ok|ja|och|så)[\s,!]+)*"
# "Jag heter Anna" is about the speaker wherever it is said.
INTRO_ANYWHERE = re.compile(rf"\b(?i:jag heter|mitt namn är)\s+{_NAME}")
# "Det här är Anna" can also present someone else, so it only counts at the start of
# a sentence, where a speaker presents themself when joining or when the call starts.
INTRO_AT_START = (
    re.compile(rf"^{_GREETING}(?i:det här är|detta är|här är|det är|jag är)\s+{_NAME}"),
    re.compile(rf"^{_GREETING}{_NAME}\s+här\b"),
)
NOT_NAMES = {"Det", "Detta", "Jag", "Vi", "Ni", "Du", "Han", "Hon", "Ja", "Nej", "Okej", "Hej"}


class DiarizeError(Exception):
    """A problem the user can fix, with a message in Swedish."""


@dataclass(frozen=True)
class Turn:
    start_s: float
    end_s: float
    speaker: int


def find_turns(wav: Path, num_speakers: int | None, progress) -> list[Turn]:
    """Who speaks when in one track. Speaker numbers are only unique within the track."""
    import sherpa_onnx  # loads onnxruntime; only needed for this step

    models = [downloads.installed_path(i) for i in ("pyannote-segmentation", "campplus")]
    if not all(m.exists() for m in models):
        raise DiarizeError(
            "Modellerna för talare saknas. Öppna Inställningar och tryck på Ladda ner."
        )
    threads = min(os.cpu_count() or 4, 8)
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(models[0])
            ),
            num_threads=threads,
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(
            model=str(models[1]), num_threads=threads
        ),
        clustering=sherpa_onnx.FastClusteringConfig(
            num_clusters=num_speakers or -1, threshold=THRESHOLD
        ),
    )

    def report(done: int, total: int) -> int:
        progress(int(done * 100 / max(total, 1)))
        return 0  # 0 = keep going

    try:
        result = sherpa_onnx.OfflineSpeakerDiarization(config).process(read_wav(wav), report)
    except RuntimeError:  # e.g. more speakers asked for than voices found
        raise DiarizeError(
            "Talaruppdelningen misslyckades. Ljudet finns kvar, försök igen."
        ) from None
    return [Turn(r.start, r.end, r.speaker) for r in result.sort_by_start_time()]


def read_wav(path: Path) -> np.ndarray:
    """Our own 16 kHz mono 16-bit WAV as floats between -1 and 1."""
    with wave.open(str(path)) as audio:
        pcm = audio.readframes(audio.getnframes())
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def label_lines(lines: list[dict], turns: dict[str, list[Turn]], mode: str) -> list[dict]:
    """Give every transcript line a "talare": the voice heard most during the line.

    In call mode a single voice on the microphone is the user ("Du"). Everyone
    else is numbered "Talare 1, 2 …" in the order they first speak.
    """
    voices = [(line["spar"], _voice(line, turns.get(line["spar"], []))) for line in lines]
    mic_voices = {v for track, v in voices if track == "mic"}
    names: dict[tuple, str] = {}
    for track, voice in voices:
        if (track, voice) in names:
            continue
        if mode == "samtal" and track == "mic" and len(mic_voices) == 1:
            names[(track, voice)] = YOU
        else:
            numbered = sum(name != YOU for name in names.values())
            names[(track, voice)] = f"Talare {numbered + 1}"
    return [line | {"talare": names[key]} for line, key in zip(lines, voices, strict=True)]


def _voice(line: dict, turns: list[Turn]) -> int:
    """The speaker with the most overlap, or the nearest one if none overlaps."""
    start, end = line["start_s"], line["slut_s"]
    if not turns:
        return -1  # no voice found on the track: treat it as one unknown speaker

    def overlap(turn: Turn) -> float:
        return min(end, turn.end_s) - max(start, turn.start_s)

    best = max(turns, key=overlap)
    if overlap(best) > 0:
        totals: dict[int, float] = {}
        for turn in turns:
            totals[turn.speaker] = totals.get(turn.speaker, 0) + max(overlap(turn), 0)
        return max(totals, key=totals.get)
    return best.speaker  # the closest turn has the least negative overlap


def diarize_meeting(
    folder: Path,
    num_speakers: int | None = None,
    progress: Progress = lambda track, percent: None,
    find=find_turns,
) -> list[dict]:
    """Label every transcript line with a speaker and save transkript.json."""
    meta = meetings.read_meta(folder)
    num_speakers = num_speakers or meta.get("antal")  # given at the start of the recording
    if meta.get("status") == "spelar in":
        raise DiarizeError("Mötet spelas in just nu. Stoppa inspelningen först.")
    try:
        data = transcribe.read_transcript(folder)
    except transcribe.TranscribeError as error:
        raise DiarizeError(str(error)) from None
    meetings.set_step(folder, STEP, "pågår")
    try:
        turns = {}
        tracks = {line["spar"] for line in data["segment"]} & TRACK_FILES.keys()
        for track in sorted(tracks):
            wav = folder / TRACK_FILES[track]
            if not wav.exists():
                raise DiarizeError("Ljudet för mötet finns inte kvar.")
            count = _speakers_on(track, num_speakers, meta.get("lage"))
            turns[track] = find(wav, count, lambda p, t=track: progress(t, p))
            log.info("track %s: %d speakers", track, len({t.speaker for t in turns[track]}))
        data["segment"] = label_lines(data["segment"], turns, meta.get("lage"))
        # New labels may point at other people, so old names would end up on the wrong person.
        data["namn"] = names_from_intros(data["segment"])
        transcribe.write_transcript(folder, data)
    except BaseException:
        meetings.set_step(folder, STEP, "misslyckades")
        raise
    meetings.set_step(folder, STEP, "klar")
    return data["segment"]


def names_from_intros(lines: list[dict]) -> dict[str, str]:
    """Names people gave themselves: "Hej, det här är Mikael", "Jakob här".

    Anywhere in the meeting, so it works when the recording starts late or someone
    joins later. A speaker who said two different names gets none, because one of
    them was about someone else.
    """
    found: dict[str, set[str]] = {}
    for line in lines:
        if "talare" not in line:
            continue
        names = INTRO_ANYWHERE.findall(line["text"])
        for sentence in re.split(r"(?<=[.!?])\s+", line["text"].strip()):
            names += [m[1] for p in INTRO_AT_START if (m := p.match(sentence))]
        for name in names:
            name = name.rstrip(".")
            if name.split()[0] not in NOT_NAMES:
                found.setdefault(line["talare"], set()).add(name)
    return {label: names.pop() for label, names in found.items() if len(names) == 1}


def _speakers_on(track: str, total: int | None, mode: str | None) -> int | None:
    # In a call the microphone is usually just the user; everyone else is on the
    # computer sound. The mic is left to find its own count so "Du" still works.
    if not total or mode != "samtal":
        return total
    return None if track == "mic" else max(total - 1, 1)


def speakers(data: dict) -> dict[str, str]:
    """Each speaker label in the transcript and the name it is shown with."""
    labels = dict.fromkeys(line["talare"] for line in data["segment"] if "talare" in line)
    return {label: data.get("namn", {}).get(label, label) for label in labels}


def rename(folder: Path, old: str, new: str) -> None:
    """Give a speaker a name everywhere in the transcript."""
    data = transcribe.read_transcript(folder)
    shown = speakers(data)
    if not shown:
        raise DiarizeError("Mötet har inga talare än. Kör: moteinspelaren diarize")
    # By label, or by name: one person split into two speakers may share a name.
    labels = [old] if old in shown else [k for k, v in shown.items() if v == old]
    if not labels or not new.strip():
        # No names in error messages (see CLAUDE.md), only a hint where to look.
        raise DiarizeError("Hittade ingen sådan talare. Kör: moteinspelaren rename")
    if new.strip() in shown or new.strip() == YOU:
        raise DiarizeError("Det namnet är redan en talares etikett. Välj ett annat namn.")
    for label in labels:
        data.setdefault("namn", {})[label] = new.strip()
    transcribe.write_transcript(folder, data)


def board_names(data_dir: Path) -> list[str]:
    """Names from styrelse.txt, as suggestions when renaming a speaker."""
    path = data_dir / "styrelse.txt"
    if not path.exists():
        return []
    lines = path.read_text("utf-8-sig").splitlines()
    return [n for n in (line.split("=")[0].split(",")[0].strip() for line in lines) if n]
