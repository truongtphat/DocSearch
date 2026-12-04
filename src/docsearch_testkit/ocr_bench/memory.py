"""Peak memory of the current process and its children while a block runs (dev tool only).

psutil is a development dependency, so this module is imported only by the benchmark.
Sampling is every 50 ms; a child process that starts and ends between two samples is missed,
which makes the peak a lower bound for very short runs.
"""

from __future__ import annotations

import threading
from types import TracebackType

import psutil

SAMPLE_INTERVAL_SECONDS = 0.05
BYTES_PER_MB = 1024 * 1024


class PeakMemory:
    """Context manager that samples the resident memory of the process tree.

    ``peak_delta_mb`` is the largest sampled total above the total at entry (never below 0).
    """

    def __init__(self, interval: float = SAMPLE_INTERVAL_SECONDS) -> None:
        self._interval = interval
        self._process = psutil.Process()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self._base = 0
        self._peak = 0

    def __enter__(self) -> PeakMemory:
        self._base = self._total_rss()
        self._peak = self._base
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join()
        self._peak = max(self._peak, self._total_rss())

    @property
    def peak_delta_mb(self) -> float:
        """Largest sampled resident size above the entry size, in MB."""
        return max(0.0, (self._peak - self._base) / BYTES_PER_MB)

    def _sample(self) -> None:
        while not self._stop.wait(self._interval):
            self._peak = max(self._peak, self._total_rss())

    def _total_rss(self) -> int:
        total = _rss(self._process)
        try:
            children = self._process.children(recursive=True)
        except psutil.Error:
            return total
        for child in children:
            total += _rss(child)
        return total


def _rss(process: psutil.Process) -> int:
    """Resident size of ``process``; 0 when it has already exited or cannot be read."""
    try:
        return int(process.memory_info().rss)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return 0
