"""Microsoft's Visual C++ files, which whisper.cpp and llama.cpp need to start.

A new Windows computer may lack them, and installing them for everyone needs an
administrator. The installed app carries them and puts them beside each program,
the first place Windows looks, so an old copy elsewhere cannot get in the way.
"""

import shutil
import sys
from pathlib import Path


def place_beside(exe: Path) -> None:
    bundle = getattr(sys, "_MEIPASS", None)  # set by PyInstaller in the installed app
    if bundle is None:
        return  # run from source: a developer's computer has them
    for source in (Path(bundle) / "vcruntime").glob("*.dll"):
        target = exe.with_name(source.name)
        if not target.exists():
            # Renamed at the end: a copy cut off halfway would otherwise be kept for good.
            half = target.with_suffix(".tmp")
            shutil.copyfile(source, half)
            half.replace(target)
