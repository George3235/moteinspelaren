"""One folder per meeting, with its audio and a meta.json the user can read.

meta.json keys are Swedish because users may open the file.
"""

import json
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
    temp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    temp.replace(folder / "meta.json")


def remove_if_empty(folder: Path) -> None:
    """Remove a meeting folder that never got any audio (only meta.json).

    rmdir refuses a folder with anything else in it, so audio is never deleted here.
    """
    (folder / "meta.json").unlink(missing_ok=True)
    folder.rmdir()
