import ctypes
import subprocess
import sys
import time

PARENT = """
import subprocess, sys
from moteinspelaren import children
wait = [sys.executable, "-c", "import time; time.sleep(60)"]
quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
ours, other = subprocess.Popen(wait, **quiet), subprocess.Popen(wait, **quiet)
children.end_with_app(ours)
print(ours.pid, other.pid, flush=True)
"""


def _alive(pid: int) -> bool:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel32.CloseHandle(handle)
    return code.value == 259  # STILL_ACTIVE


def test_only_our_own_programs_end_when_the_app_ends():
    parent = subprocess.run(
        [sys.executable, "-c", PARENT], capture_output=True, text=True, timeout=30
    )
    pid, other = map(int, parent.stdout.split())
    for _ in range(50):
        if not _alive(pid):
            break
        time.sleep(0.1)
    try:
        assert not _alive(pid)
        assert _alive(other)  # e.g. the browser with the update page
    finally:
        subprocess.run(["taskkill", "/F", "/PID", str(other)], capture_output=True)
