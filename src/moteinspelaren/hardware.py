"""Measure RAM and graphics memory on Windows, using only the standard library."""

import ctypes
import threading
import winreg
from dataclasses import dataclass

# Registry class key that holds one subkey per display adapter.
DISPLAY_ADAPTERS_KEY = (
    r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
)

# Set when a job had to go on without the graphics card, so the window can say why it is slow.
gpu_failed = threading.Event()


@dataclass(frozen=True)
class Gpu:
    name: str
    vram_bytes: int


@dataclass(frozen=True)
class Hardware:
    ram_bytes: int
    gpus: list[Gpu]

    @property
    def max_vram_bytes(self) -> int:
        return max((gpu.vram_bytes for gpu in self.gpus), default=0)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def total_ram_bytes() -> int:
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(_MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed")
    return status.ullTotalPhys


def registry_int(value: int | bytes) -> int:
    """Memory sizes are stored as QWORD, DWORD or little-endian bytes depending on driver."""
    if isinstance(value, bytes):
        return int.from_bytes(value, "little")
    return int(value)


def list_gpus() -> list[Gpu]:
    # WMI's AdapterRAM caps at 4 GB, so read the driver's own value from the registry.
    gpus = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, DISPLAY_ADAPTERS_KEY) as root:
        index = 0
        while True:
            try:
                subkey = winreg.EnumKey(root, index)
            except OSError:
                break
            index += 1
            if not subkey.isdigit():  # skips "Properties" and similar
                continue
            try:
                with winreg.OpenKey(root, subkey) as key:
                    name = winreg.QueryValueEx(key, "DriverDesc")[0]
                    vram = _read_vram(key)
            except OSError:
                continue  # adapter without memory info or without read access
            gpus.append(Gpu(name, vram))
    # Old driver installs leave duplicate entries behind.
    return list(dict.fromkeys(gpus))


def _read_vram(key) -> int:
    try:
        return registry_int(winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0])
    except FileNotFoundError:
        return registry_int(winreg.QueryValueEx(key, "HardwareInformation.MemorySize")[0])


def detect() -> Hardware:
    return Hardware(ram_bytes=total_ram_bytes(), gpus=list_gpus())
