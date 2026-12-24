# Recipe for PyInstaller. Run from the project folder:
#   uv run --group build pyinstaller installer/moteinspelaren.spec --noconfirm
# The result is the folder dist/Moteinspelaren. A folder, not one big exe: it starts
# faster, and antivirus programs react less to it.
import os
import sys
from importlib.metadata import distribution
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

from moteinspelaren import __version__

ROOT = Path(SPECPATH).parent
NAME = "Moteinspelaren"
SYSTEM32 = Path(os.environ["SystemRoot"]) / "System32"
# Microsoft's Visual C++ files for whisper.cpp and llama.cpp, see moteinspelaren/runtime.py.
VC_FILES = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcomp140.dll")

# Every package's own license text must follow the program. proxy-tools and
# sherpa-onnx-core carry no file; they are named in THIRD_PARTY_LICENSES.
PACKAGES = (
    "bottle cffi clr-loader comtypes lxml numpy pyaudiowpatch pycparser pyinstaller python-docx "
    "pythonnet pywebview sherpa-onnx typing-extensions"
).split()


def license_files():
    yield Path(sys.base_prefix) / "LICENSE.txt", "licenser/python"
    for package in PACKAGES:
        for file in distribution(package).files:
            in_info = file.parts[0].endswith(".dist-info")
            if in_info and file.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                subfolder = "/".join(file.parts[1:-1])
                yield file.locate(), f"licenser/{package}/{subfolder}"


build = Analysis(
    [str(ROOT / "installer" / "start.py")],
    binaries=collect_dynamic_libs("sherpa_onnx"),
    datas=[
        *collect_data_files("moteinspelaren"),
        *((str(SYSTEM32 / name), "vcruntime") for name in VC_FILES),
        *((str(source), folder) for source, folder in license_files()),
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_LICENSES"), "."),
    ],
    hiddenimports=["moteinspelaren.tray"],
    excludes=["tkinter", "pytest", "setuptools"],
)
# Part of Windows 10 and 11; copies found on the build computer would only be older.
build.binaries = [
    item for item in build.binaries if not item[0].lower().startswith(("api-ms-win", "ucrtbase"))
]
exe = EXE(
    PYZ(build.pure),
    build.scripts,
    exclude_binaries=True,
    name=NAME,
    icon=str(ROOT / "src" / "moteinspelaren" / "web" / "logo.ico"),
    console=False,
    upx=False,  # packed programs are often flagged as viruses
)
COLLECT(exe, build.binaries, build.datas, name=NAME, upx=False)
print(f"Built {NAME} {__version__}")
