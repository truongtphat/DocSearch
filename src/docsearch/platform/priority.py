"""Process priority for OCR workers (Win32 only; a no-op on other systems).

This is the only module that calls Win32 for priorities. Lowering priority is best effort:
a worker that cannot lower its priority still runs, so the caller only learns the outcome
from the return value.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
PROCESS_SET_INFORMATION = 0x0200


def set_below_normal(pid: int) -> bool:
    """Put process ``pid`` in the below-normal priority class.

    Returns ``True`` when the priority was changed. Returns ``False`` when the change failed
    or the system is not Windows (where nothing is changed).
    """
    if sys.platform != "win32":
        return False
    return _set_priority_class_win32(pid)


def _set_priority_class_win32(pid: int) -> bool:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    open_process = kernel32.OpenProcess
    open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    open_process.restype = wintypes.HANDLE
    set_class = kernel32.SetPriorityClass
    set_class.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    set_class.restype = wintypes.BOOL
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    handle = open_process(PROCESS_SET_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        return bool(set_class(handle, BELOW_NORMAL_PRIORITY_CLASS))
    finally:
        close_handle(handle)
