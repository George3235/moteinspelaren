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
# Every package's own license text must follow the program. proxy-tools and
# sherpa-onnx-core carry no file; they are named in THIRD_PARTY_LICENSES.
PACKAGES = (
    "bottle cffi clr-loader comtypes flatbuffers lxml numpy onnxruntime-directml packaging "
    "protobuf pyaudiowpatch pycparser pyinstaller python-docx pythonnet pywebview sherpa-onnx "
    "typing-extensions"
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
    binaries=collect_dynamic_libs("sherpa_onnx") + collect_dynamic_libs("onnxruntime"),
    datas=[
        *collect_data_files("moteinspelaren"),
        *((str(source), folder) for source, folder in license_files()),
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_LICENSES"), "."),
    ],
    hiddenimports=["moteinspelaren.tray"],
    excludes=["tkinter", "pytest", "setuptools", "sympy", "mpmath"],
)
# Part of Windows 10 and 11; copies found on the build computer would only be older.
build.binaries = [
    item for item in build.binaries if not item[0].lower().startswith(("api-ms-win", "ucrtbase"))
]
# Microsoft's Visual C++ files: the ones in Windows. PyInstaller would otherwise take
# whatever is first on the build computer's PATH, for example an old one from Java.
VC_FILES = ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll")
build.binaries = [
    (name, str(SYSTEM32 / name), kind) if name.lower() in VC_FILES else (name, source, kind)
    for name, source, kind in build.binaries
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
