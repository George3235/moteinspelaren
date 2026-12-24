"""One folder per meeting, with its audio and a meta.json the user can read.

meta.json keys are Swedish because users may open the file.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from moteinspelaren import paths

MODES = ("samtal", "fysiskt")


def meetings_dir() -> Path:
    return paths.data_dir() / "moten"


def new_meeting(mode: str, now: datetime | None = None) -> Path:
    """Create the folder for a new meeting and write its first meta.json."""
    if mode not in MODES:
        raise ValueError(f"Okänt läge: {mode}")
    now = now or datetime.now().astimezone()
    base = now.strftime("%Y-%m-%d_%H%M")
    folder = meetings_dir() / base
    number = 2
    while folder.exists():  # two meetings started the same minute
        folder = meetings_dir() / f"{base}-{number}"
        number += 1
    folder.mkdir(parents=True)
    write_meta(
        folder,
        {
            "id": folder.name,
            "lage": mode,
            "startad": now.isoformat(timespec="seconds"),
            "langd_s": 0.0,
            "pauser": [],
            "status": "spelar in",
        },
    )
    return folder


def read_meta(folder: Path) -> dict:
    return json.loads((folder / "meta.json").read_text("utf-8"))


def write_meta(folder: Path, meta: dict) -> None:
    # Write to a temp file first so a crash never leaves half a meta.json.
    temp = folder / "meta.json.tmp"
    with open(temp, "w", encoding="utf-8") as file:
        file.write(json.dumps(meta, ensure_ascii=False, indent=2))
        file.flush()
        os.fsync(file.fileno())  # after a power cut the renamed file could else be empty
    temp.replace(folder / "meta.json")


def remove_if_empty(folder: Path) -> None:
    """Remove a meeting folder that never got any audio (only meta.json).

    rmdir refuses a folder with anything else in it, so audio is never deleted here.
    """
    (folder / "meta.json").unlink(missing_ok=True)
    folder.rmdir()


def latest(having: str = "mic.wav") -> Path | None:
    """The newest meeting that has the file `having` (audio by default).

    Names start with the date, so they sort by time.
    """
    if not meetings_dir().exists():
        return None
    folders = sorted(p for p in meetings_dir().iterdir() if (p / having).exists())
    return folders[-1] if folders else None


def find(meeting_id: str) -> Path | None:
    """The folder for a meeting id typed by the user; never a path outside moten."""
    if Path(meeting_id).name != meeting_id or meeting_id in (".", ".."):
        return None
    folder = meetings_dir() / meeting_id
    return folder if folder.is_dir() else None


def set_step(folder: Path, step: str, status: str) -> None:
    """Status per processing step: väntar, pågår, klar or misslyckades."""
    meta = read_meta(folder)
    meta.setdefault("steg", {})[step] = status
    write_meta(folder, meta)
