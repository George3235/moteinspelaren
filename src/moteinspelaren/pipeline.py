"""The whole chain after a recording: transcript, speakers, documents.

Each step is saved when it is done (meta.json "steg"), so a new run goes on
where the last one stopped. The audio is deleted only when every step has
succeeded; if one fails the audio stays so the chain can be tried again.
"""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from moteinspelaren import diarize, meetings, paths, summarize, templates, transcribe
from moteinspelaren.recording import TRACK_FILES
from moteinspelaren.tiers import Tier

log = logging.getLogger(__name__)

STEPS = (transcribe.STEP, diarize.STEP, summarize.STEP)
Report = Callable[[str], None]


def make_documents(folder: Path, template: templates.Template, present: list[str] | None):
    """Write anteckningar.md and sammanfattning.md from underlag.json."""
    meta = meetings.read_meta(folder)
    data = transcribe.read_transcript(folder)
    underlag = summarize.read_underlag(folder)
    fields = {
        "organisation": summarize.organisation(),
        "datum": meta["startad"][:10],
        "langd": _length(meta.get("langd_s", 0)),
        **_attendance(data, present),
    }
    lines = summarize.transcript_lines(data)
    notes, summary = templates.render(template, underlag, fields, lines, meta.get("pauser", []))
    templates.write(folder, notes, summary)
    # Written again by the app, so no longer corrected by hand.
    meta = meetings.read_meta(folder)
    meetings.write_meta(folder, {k: v for k, v in meta.items() if k != "redigerad"})


def _attendance(data: dict, present: list[str] | None) -> dict:
    # Without a list of who was there, only speakers who got a name are known;
    # a silent member would otherwise be listed as absent (Q78).
    if present:
        board = diarize.board_names(paths.data_dir())
        absent = [name for name in board if name not in present]
        return {"deltagare": ", ".join(present), "franvarande": ", ".join(absent) or "inga"}
    named = [
        name
        for label, name in diarize.speakers(data).items()
        if name != label  # still "Talare 2" or "Du": no name yet
    ]
    return {"deltagare": ", ".join(named) or summarize.UNKNOWN, "franvarande": summarize.UNKNOWN}


def _length(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def process(
    folder: Path,
    tier: Tier,
    gpu: bool,
    template: templates.Template,
    present: list[str] | None = None,
    speaker_count: int | None = None,
    report: Report = lambda text: None,
    track_progress=lambda track, percent: None,
    piece_progress=lambda done, total: None,
) -> None:
    """Run every step that is not done yet, then delete the audio."""
    steps = meetings.read_meta(folder).get("steg", {})
    if steps.get(transcribe.STEP) != "klar":
        report("Transkriberar …")
        transcribe.transcribe_meeting(folder, tier, gpu, track_progress)
        steps = {}  # a new transcript makes the later steps out of date
    if steps.get(diarize.STEP) != "klar":
        report("Delar upp per talare …")
        diarize.diarize_meeting(folder, speaker_count, track_progress)
    report("Skriver dokumenten …")
    documents(folder, tier, gpu, template, present, piece_progress)


def documents(folder, tier, gpu, template, present=None, piece_progress=lambda d, t: None):
    """Ask the language model, write both documents, and delete the audio if all is done."""
    summarize.summarize_meeting(folder, tier, gpu, template, piece_progress)
    try:
        make_documents(folder, template, present)
    except BaseException:
        meetings.set_step(folder, summarize.STEP, "misslyckades")
        raise
    meetings.set_step(folder, summarize.STEP, "klar")
    delete_audio(folder)


def delete_audio(folder: Path) -> bool:
    """Delete the audio, but only when every step has succeeded."""
    meta = meetings.read_meta(folder)
    if any(meta.get("steg", {}).get(step) != "klar" for step in STEPS):
        return False
    for name in TRACK_FILES.values():
        (folder / name).unlink(missing_ok=True)
    meetings.write_meta(
        folder, meta | {"ljud_raderat": datetime.now().isoformat(timespec="seconds")}
    )
    log.info("audio deleted for meeting %s", folder.name)
    return True
