"""Start of the built program: opens the window. PyInstaller needs a plain script."""

import sys

from moteinspelaren.cli import main

sys.exit(main(sys.argv[1:] or ["app"]))
