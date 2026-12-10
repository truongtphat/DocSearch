"""Power and CPU readings for auto-pause (M6-T04). Win32 only; other systems report idle.

This is the only module that calls Win32 for power and CPU figures. The CPU figure is the
busy share of the whole machine, minus the time used by this process and its child processes
(the OCR workers), so the app does not pause itself. Reads are best effort: a failed call gives
"not on battery" or the previous value, and the error is not raised.
"""

from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Callable, Iterable, Mapping
from ctypes import wintypes
from dataclasses import dataclass

AC_OFFLINE = 0
TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
INVALID_HANDLE = -1
MAX_EXE_NAME = 260


@dataclass(frozen=True, slots=True)
class PowerState:
    """What auto-pause needs: whether the PC runs on battery and the CPU share in use (0-100)."""

    on_battery: bool
    cpu_percent: float


@dataclass(frozen=True, slots=True)
class CpuTimes:
    """Cumulative machine CPU time in 100 ns units: ``idle`` and ``total`` (idle included)."""

    idle: int
    total: int


def cpu_percent_between(before: CpuTimes, after: CpuTimes, own_busy: int = 0) -> float:
    """Busy share (0-100) of the machine between two samples, not counting ``own_busy``.

    ``own_busy`` is the CPU time (100 ns) used by this app's processes in the same interval.
    A sample with no elapsed time gives 0.
    """
    total_delta = after.total - before.total
    if total_delta <= 0:
        return 0.0
    idle_delta = after.idle - before.idle
    busy = total_delta - idle_delta - own_busy
    return min(100.0, max(0.0, busy * 100.0 / total_delta))


def descendants_of(root: int, parents: Mapping[int, int]) -> frozenset[int]:
    """``root`` and every process below it, given a map of process id to parent id."""
    found = {root}
    changed = True
    while changed:
        changed = False
        for pid, parent in parents.items():
            if parent in found and pid not in found:
                found.add(pid)
                changed = True
    return frozenset(found)


class PowerProbe:
    """Reads the power state; keeps the last CPU sample so each read gives a share of time.

    The first read after creation has no earlier sample, so its CPU figure is 0.
    """

    def __init__(
        self,
        *,
        windows: bool = sys.platform == "win32",
        read_ac_line: Callable[[], int] | None = None,
        read_machine: Callable[[], CpuTimes] | None = None,
        read_own_busy: Callable[[], int] | None = None,
    ) -> None:
        self._windows = windows
        self._read_ac = _ac_line_win32 if read_ac_line is None else read_ac_line
        self._read_machine = _machine_times_win32 if read_machine is None else read_machine
        self._read_own = _own_busy_win32 if read_own_busy is None else read_own_busy
        self._previous: tuple[CpuTimes, int] | None = None

    def read(self) -> PowerState:
        """Battery and CPU figures now. Not Windows: on AC and 0 percent."""
        if not self._windows:
            return PowerState(on_battery=False, cpu_percent=0.0)
        on_battery = self._read_ac() == AC_OFFLINE
        machine = self._read_machine()
        own = self._read_own()
        cpu = self._cpu_share(machine, own)
        return PowerState(on_battery=on_battery, cpu_percent=cpu)

    def _cpu_share(self, machine: CpuTimes, own: int) -> float:
        previous = self._previous
        self._previous = (machine, own)
        if previous is None:
            return 0.0
        before, own_before = previous
        return cpu_percent_between(before, machine, own_busy=max(0, own - own_before))


def _ac_line_win32() -> int:  # pragma: no cover - needs Windows
    class SystemPowerStatus(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", wintypes.DWORD),
            ("BatteryFullLifeTime", wintypes.DWORD),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    status = SystemPowerStatus()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return -1
    return int(status.ACLineStatus)


def _filetime_value(stamp: wintypes.FILETIME) -> int:
    return (stamp.dwHighDateTime << 32) | stamp.dwLowDateTime


def _machine_times_win32() -> CpuTimes:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    idle = wintypes.FILETIME()
    kernel = wintypes.FILETIME()
    user = wintypes.FILETIME()
    if not kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        return CpuTimes(idle=0, total=0)
    # Kernel time includes idle time on Windows, so the total is kernel + user.
    return CpuTimes(
        idle=_filetime_value(idle),
        total=_filetime_value(kernel) + _filetime_value(user),
    )


class _ProcessEntry(ctypes.Structure):  # pragma: no cover - needs Windows
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * MAX_EXE_NAME),
    ]


def _process_parents_win32() -> dict[int, int]:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == INVALID_HANDLE or not snapshot:
        return {}
    parents: dict[int, int] = {}
    try:
        entry = _ProcessEntry()
        entry.dwSize = ctypes.sizeof(_ProcessEntry)
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return parents


def _process_busy_win32(pid: int) -> int:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return 0
    try:
        created = wintypes.FILETIME()
        exited = wintypes.FILETIME()
        kernel = wintypes.FILETIME()
        user = wintypes.FILETIME()
        ok = kernel32.GetProcessTimes(
            handle,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        if not ok:
            return 0
        return _filetime_value(kernel) + _filetime_value(user)
    finally:
        kernel32.CloseHandle(handle)


def sum_busy(pids: Iterable[int], read_one: Callable[[int], int]) -> int:
    """Total of ``read_one`` over ``pids`` (kept separate so the sum is testable)."""
    return sum(read_one(pid) for pid in pids)


def _own_busy_win32() -> int:  # pragma: no cover - needs Windows
    tree = descendants_of(os.getpid(), _process_parents_win32())
    return sum_busy(tree, _process_busy_win32)


# Public names of the Win32 readers, shared with ``platform/resources.py`` (M10-T07).
machine_times = _machine_times_win32
process_parents = _process_parents_win32
process_busy = _process_busy_win32
