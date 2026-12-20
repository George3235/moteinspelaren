"""Delete what was said in a meeting 15 days after it (PLAN.md, Radering).

The notes, the transcript and the material for the documents go; the summary
and meta.json stay. Checked every time a command runs. Each deletion is
written to loggar\\radering.log with the date and what kind of file, never
what was in it.
"""

from datetime import datetime, timedelta
from pathlib import Path

from moteinspelaren import meetings, paths

KEEP = timedelta(days=15)
EXPIRING = (
    "transkript.json", "anteckningar.md", "underlag.json",
    "mic.whisper.json", "system.whisper.json",  # left behind if transcription was killed
)  # fmt: skip
KIND = {
    "transkript.json": "transkript",
    "anteckningar.md": "anteckningar",
    "underlag.json": "underlag",
    "mic.whisper.json": "transkript",
    "system.whisper.json": "transkript",
}


def deletion_date(meta: dict) -> datetime:
    return datetime.fromisoformat(meta["startad"]) + KEEP


def purge_expired(now: datetime | None = None) -> list[str]:
    """Delete expired files in every meeting. Returns the ids of the meetings touched."""
    if not meetings.meetings_dir().exists():
        return []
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
        names = list(dict.fromkeys(names))
        if names:
            _log(current, folder, names)
            touched.append(folder.name)
    return touched


def _log(when: datetime, folder: Path, names: list[str]) -> None:
    log_dir = paths.data_dir() / "loggar"
    log_dir.mkdir(parents=True, exist_ok=True)
    kinds = ", ".join(dict.fromkeys(KIND[n] for n in names))
    with open(log_dir / "radering.log", "a", encoding="utf-8") as log:
        log.write(f"{when:%Y-%m-%d %H:%M} {folder.name}: {kinds}\n")
