"""Corrections made in the window: a document's text, and lines taken out of the transcript.

PLAN.md, Redigera i appen: correct the documents before export, and delete parts
of the transcript afterwards (for example a sensitive point that was recorded).
"""

import re
from datetime import datetime
from pathlib import Path

from moteinspelaren import export, meetings, retention, summarize, templates, transcribe

# The notes end with the transcript under this heading; it is not edited as text.
TRANSCRIPT_HEADING = "\n---\n## Transkript"


class EditError(Exception):
    """A problem the user can fix, with a message in Swedish."""


def editable(folder: Path, kind: str) -> str:
    """The part of a document the user may correct: the notes without their transcript."""
    text = export.document(folder, kind)
    return text.split(TRANSCRIPT_HEADING)[0] if kind == "anteckningar" else text


def save_document(folder: Path, kind: str, text: str) -> None:
    """Replace the editable part; the transcript and the draft label stay."""
    old = export.document(folder, kind)
    text = text.replace("\r\n", "\n").rstrip() + "\n"
    if kind == "anteckningar" and TRANSCRIPT_HEADING in old:
        text = text.rstrip("\n") + "\n" + TRANSCRIPT_HEADING + old.split(TRANSCRIPT_HEADING, 1)[1]
    path = folder / export.KINDS[kind]
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(templates.labelled(text), "utf-8")
    temp.replace(path)
    meta = meetings.read_meta(folder)
    edited = sorted(set(meta.get("redigerad", [])) | {kind})
    meetings.write_meta(folder, meta | {"redigerad": edited})


def delete_lines(folder: Path, lines: list[dict], now: datetime | None = None) -> int:
    """Delete transcript lines, given as {"index", "text"} as the window showed them.

    The text is checked, so a stale window never deletes the wrong line. The lines
    also go from the transcript at the end of the notes. Returns how many went.
    """
    data = transcribe.read_transcript(folder)
    segments = data["segment"]
    chosen = set()
    for line in lines:
        index = line.get("index")
        if not isinstance(index, int) or not 0 <= index < len(segments):
            raise EditError("Transkriptet har ändrats. Öppna mötet igen och försök på nytt.")
        if segments[index]["text"] != line.get("text"):
            raise EditError("Transkriptet har ändrats. Öppna mötet igen och försök på nytt.")
        chosen.add(index)
    if not chosen:
        return 0
    gone = [segments[i] for i in sorted(chosen)]
    data["segment"] = [s for i, s in enumerate(segments) if i not in chosen]
    transcribe.write_transcript(folder, data)
    _remove_from_notes(folder, gone)
    retention.log_deletion(now or datetime.now(), folder, ["transkriptrader"])
    return len(gone)


def _remove_from_notes(folder: Path, gone: list[dict]) -> None:
    path = folder / templates.NOTES
    if not path.exists():
        return
    head, heading, tail = path.read_text("utf-8").partition(TRANSCRIPT_HEADING)
    if not heading:
        return  # an own template without the transcript section
    for line in gone:
        # "[00:12:05] Anna: text"; any name, since the speaker may have been renamed.
        when = re.escape(summarize.clock(line["start_s"]))
        pattern = rf"^\[{when}\] [^\n]*?: {re.escape(line['text'])}\n?"
        tail = re.sub(pattern, "", tail, count=1, flags=re.MULTILINE)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(head + heading + tail, "utf-8")
    temp.replace(path)
