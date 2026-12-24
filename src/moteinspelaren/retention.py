"""Delete what was said in a meeting 15 days after it (PLAN.md, Radering).

The notes, the transcript, the material for the documents, the agenda and the
attendance go; the summary and the rest of meta.json stay. Checked every time
a command runs. Each deletion is written to loggar\\radering.log with the date
and what kind of file, never what was in it.
"""

import shutil
from datetime import datetime, timedelta
from pathlib import Path

from moteinspelaren import meetings, paths

KEEP = timedelta(days=15)
WARN = timedelta(days=3)  # PLAN.md: a Windows notification 3 days before
DOOMED = ".raderas-"  # a meeting being deleted; never listed, removed at the next check
EXPIRING = (
    "transkript.json", "anteckningar.md", "underlag.json",
    "mic.whisper.json", "system.whisper.json",  # left behind if transcription was killed
    "dagordning.txt",
)  # fmt: skip
KIND = {
    "transkript.json": "transkript",
    "anteckningar.md": "anteckningar",
    "underlag.json": "underlag",
    "mic.whisper.json": "transkript",
    "system.whisper.json": "transkript",
    "dagordning.txt": "dagordning",
    "narvaro": "närvaro",
}


def deletion_date(meta: dict) -> datetime:
    return datetime.fromisoformat(meta["startad"]) + KEEP


def reminders_due(now: datetime | None = None) -> list[str]:
    """Meetings whose notes go within 3 days and that have not been reminded yet.

    Each one is marked in meta.json, so the reminder is shown only once.
    """
    if not meetings.meetings_dir().exists():
        return []
    due = []
    for folder in sorted(meetings.meetings_dir().iterdir()):
        try:
            meta = meetings.read_meta(folder)
            deleted = deletion_date(meta)
        except (OSError, ValueError, KeyError):
            continue
        current = now or datetime.now(deleted.tzinfo)
        has_notes = any((folder / name).exists() for name in ("transkript.json", "anteckningar.md"))
        if meta.get("paminnelse") or not has_notes or not current >= deleted - WARN:
            continue
        meetings.write_meta(folder, meta | {"paminnelse": True})
        due.append(folder.name)
    return due


def purge_expired(now: datetime | None = None) -> list[str]:
    """Delete expired files in every meeting. Returns the ids of the meetings touched."""
    if not meetings.meetings_dir().exists():
        return []
    _remove_doomed()
    touched = []
    for folder in sorted(meetings.meetings_dir().iterdir()):
        try:
            meta = meetings.read_meta(folder)
            due = deletion_date(meta)
        except (OSError, ValueError, KeyError):
            continue  # not a meeting folder we made
        current = now or datetime.now(due.tzinfo)
        if current < due:
            continue
        names = []
        for name in EXPIRING:
            for path in (folder / name, folder / (name + ".tmp")):
                try:
                    if path.exists():
                        path.unlink()
                        names.append(name)
                except OSError:
                    pass  # open in another program; tried again at the next command
        if "narvaro" in meta:
            # Who was there is only needed to write the documents again (George, 2026-12-21).
            meetings.write_meta(folder, {k: v for k, v in meta.items() if k != "narvaro"})
            names.append("narvaro")
        names = list(dict.fromkeys(names))
        if names:
            log_deletion(current, folder, [KIND[n] for n in names])
            touched.append(folder.name)
    return touched


def delete_meeting(folder: Path, now: datetime | None = None) -> None:
    """Radera möte: the whole folder at once, summary and audio included (PLAN.md).

    The folder is first renamed, which fails as a whole if a file in it is open
    (OSError, nothing deleted, the user can try again). Once renamed it is gone from
    the app; anything rmtree cannot remove now is removed at the next check.
    """
    if folder.resolve().parent != meetings.meetings_dir().resolve():
        raise ValueError("not a meeting folder")  # never delete anything else
    doomed = folder.with_name(DOOMED + folder.name)
    folder.rename(doomed)
    log_deletion(now or datetime.now(), folder, ["hela mötet"])
    shutil.rmtree(doomed, ignore_errors=True)


def _remove_doomed() -> None:
    for folder in meetings.meetings_dir().glob(DOOMED + "*"):
        shutil.rmtree(folder, ignore_errors=True)


def log_deletion(when: datetime, folder: Path, kinds: list[str]) -> None:
    """One line in loggar\\radering.log: date, meeting and what kind, never the content."""
    log_dir = paths.data_dir() / "loggar"
    log_dir.mkdir(parents=True, exist_ok=True)
    kinds = ", ".join(dict.fromkeys(kinds))
    with open(log_dir / "radering.log", "a", encoding="utf-8") as log:
        log.write(f"{when:%Y-%m-%d %H:%M} {folder.name}: {kinds}\n")
