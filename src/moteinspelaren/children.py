"""Make Windows end our child programs (llama.cpp's server) when the app ends.

The work runs on background threads. If the window is closed in the middle of it,
those threads just stop, and llama-server would go on listening on 127.0.0.1.
A Windows job object with "kill on job close" ends the programs in it
as soon as the app itself ends, also after a crash.

Also here: recognising that Windows refused to run one of our programs.
"""

import ctypes
import logging
import subprocess
from ctypes import wintypes

log = logging.getLogger(__name__)

_KILL_ON_JOB_CLOSE = 0x2000
_EXTENDED_LIMIT_INFORMATION = 9
_job = None  # kept for the life of the app; closing it ends the children


BLOCKED = (
    "Windows säkerhetsskydd (Smart appkontroll) stoppade ett av appens program. "
    "Mötet och ljudet finns kvar. Sök efter en uppdatering av appen och försök igen."
)


def blocked(reason: Exception | int) -> bool:
    """True if Windows' application control refused a program or one of its files.

    `reason` is the error from starting it, or its exit code when a DLL was refused.
    """
    if isinstance(reason, int):
        return reason == 0xC0E90002
    return getattr(reason, "winerror", None) == 4551


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def end_with_app(process: subprocess.Popen) -> None:
    """Put one of our programs in the job. Only those: a browser that the app opened
    would otherwise close together with the app."""
    global _job
    if _job is None:
        _job = _new_job()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if not kernel32.AssignProcessToJobObject(
        wintypes.HANDLE(_job), wintypes.HANDLE(int(process._handle))
    ):
        # The app still works; only a crash could then leave the program running.
        log.warning("job object not used (error %s)", ctypes.get_last_error())


def _new_job() -> int | None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    job = kernel32.CreateJobObjectW(None, None)
    limits = _ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
    kernel32.SetInformationJobObject(
        wintypes.HANDLE(job),
        _EXTENDED_LIMIT_INFORMATION,
        ctypes.byref(limits),
        ctypes.sizeof(limits),
    )
    return job
