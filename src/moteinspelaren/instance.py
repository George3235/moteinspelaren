"""Only one window at a time: a second start brings the running one forward.

Two would record and process the same meetings. The installer looks for the same
name (AppMutex) to know that the app must be closed before it is replaced.
"""

import ctypes
from ctypes import wintypes

MUTEX = "Moteinspelaren-app"
ALREADY_EXISTS = 183
SW_RESTORE = 9
_mutex = None  # kept for the life of the app


def is_first(name: str = MUTEX) -> bool:
    global _mutex
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    handle = kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == ALREADY_EXISTS:
        kernel32.CloseHandle(wintypes.HANDLE(handle))
        return False
    _mutex = handle
    return True


def show_running(title: str) -> None:
    """Also finds the window when it is hidden behind the tray icon."""
    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.restype = wintypes.HWND
    window = wintypes.HWND(user32.FindWindowW(None, title))
    if window:
        user32.ShowWindow(window, SW_RESTORE)
        user32.SetForegroundWindow(window)
