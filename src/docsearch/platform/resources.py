"""Memory and CPU readings of DocSearch's own processes, for the diagnostic log (M10-T07).

Win32 only; on other systems :meth:`ResourceProbe.read` returns ``None``. Reads are best
effort: a process that cannot be opened counts as zero. CPU time comes from the same calls as
auto-pause (``platform/power.py``); memory from ``K32GetProcessMemoryInfo`` and
``GlobalMemoryStatusEx``.
"""

from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Callable, Iterable
from ctypes import wintypes
from dataclasses import dataclass

from docsearch.platform.power import (
    PROCESS_QUERY_LIMITED_INFORMATION,
    CpuTimes,
    descendants_of,
    machine_times,
    process_busy,
    process_parents,
)


@dataclass(frozen=True, slots=True)
class ProcessMemory:
    """Memory of one process in bytes: working set now, its peak, and private bytes."""

    working_set: int
    peak_working_set: int
    private: int


@dataclass(frozen=True, slots=True)
class MachineMemory:
    """Physical memory of the PC in bytes, and the share in use (0-100)."""

    total: int
    available: int
    load_percent: int


@dataclass(frozen=True, slots=True)
class ResourceReading:
    """One reading of a group of processes (summed) and of the machine.

    ``busy`` is the CPU time of the group in 100 ns units, ``machine`` the machine's CPU times.
    """

    processes: int
    memory: ProcessMemory
    busy: int
    machine: CpuTimes
    machine_memory: MachineMemory


def sum_memory(figures: Iterable[ProcessMemory]) -> ProcessMemory:
    """The sum of several processes' memory figures."""
    working = peak = private = 0
    for figure in figures:
        working += figure.working_set
        peak += figure.peak_working_set
        private += figure.private
    return ProcessMemory(working_set=working, peak_working_set=peak, private=private)


class ResourceProbe:
    """Reads this process, and with ``include_children`` its child processes too.

    The background indexer includes its OCR workers; the desktop app reads only itself, because
    its child is the indexer, which logs its own figures.
    """

    def __init__(
        self,
        *,
        include_children: bool,
        windows: bool = sys.platform == "win32",
        pid: int | None = None,
        read_parents: Callable[[], dict[int, int]] = process_parents,
        read_memory: Callable[[int], ProcessMemory] | None = None,
        read_busy: Callable[[int], int] = process_busy,
        read_machine: Callable[[], CpuTimes] = machine_times,
        read_machine_memory: Callable[[], MachineMemory] | None = None,
    ) -> None:
        self._include_children = include_children
        self._windows = windows
        self._pid = os.getpid() if pid is None else pid
        self._read_parents = read_parents
        self._read_memory = _process_memory_win32 if read_memory is None else read_memory
        self._read_busy = read_busy
        self._read_machine = read_machine
        self._read_machine_memory = (
            _machine_memory_win32 if read_machine_memory is None else read_machine_memory
        )

    def read(self) -> ResourceReading | None:
        """Figures now, or ``None`` when not on Windows."""
        if not self._windows:
            return None
        pids = (
            descendants_of(self._pid, self._read_parents())
            if self._include_children
            else frozenset({self._pid})
        )
        return ResourceReading(
            processes=len(pids),
            memory=sum_memory(self._read_memory(pid) for pid in pids),
            busy=sum(self._read_busy(pid) for pid in pids),
            machine=self._read_machine(),
            machine_memory=self._read_machine_memory(),
        )


class _MemoryCounters(ctypes.Structure):  # pragma: no cover - needs Windows
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def _process_memory_win32(pid: int) -> ProcessMemory:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    zero = ProcessMemory(working_set=0, peak_working_set=0, private=0)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return zero
    try:
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(_MemoryCounters)
        if not kernel32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return zero
        return ProcessMemory(
            working_set=int(counters.WorkingSetSize),
            peak_working_set=int(counters.PeakWorkingSetSize),
            private=int(counters.PrivateUsage),
        )
    finally:
        kernel32.CloseHandle(handle)


class _MemoryStatus(ctypes.Structure):  # pragma: no cover - needs Windows
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _machine_memory_win32() -> MachineMemory:  # pragma: no cover - needs Windows
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(_MemoryStatus)
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return MachineMemory(total=0, available=0, load_percent=0)
    return MachineMemory(
        total=int(status.ullTotalPhys),
        available=int(status.ullAvailPhys),
        load_percent=int(status.dwMemoryLoad),
    )
