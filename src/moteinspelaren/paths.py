"""Where the app keeps its data on disk.

Everything lives under %LOCALAPPDATA%\\Moteinspelaren, which other Windows
accounts cannot read. Folder names are Swedish because users may open them.
"""

import errno
import os
from pathlib import Path

APP_FOLDER = "Moteinspelaren"


def data_dir() -> Path:
    """Root data folder. MOTEINSPELAREN_HOME overrides it (used by tests)."""
    override = os.environ.get("MOTEINSPELAREN_HOME")
    if override:
        return Path(override)
    return Path(os.environ["LOCALAPPDATA"]) / APP_FOLDER


def models_dir() -> Path:
    return data_dir() / "modeller"


def bin_dir() -> Path:
    return data_dir() / "bin"


DISK_FULL = "Disken är full. Frigör plats och försök igen."


def is_disk_full(error: BaseException) -> bool:
    return isinstance(error, OSError) and error.errno == errno.ENOSPC
