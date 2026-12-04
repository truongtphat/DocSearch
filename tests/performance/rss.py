"""Peak resident-memory sampler shared by the performance tests (M2-T14, M3-T13).

:class:`PeakRss` samples the resident set size (RSS) in a background thread every
``interval`` seconds. With ``include_children`` it adds the RSS of every child process
(recursively), which is how the OCR worker processes are counted. The peak is the largest
sum seen, so it is only as exact as the sampling interval.
"""

from __future__ import annotations

import threading
from types import TracebackType

import psutil

RSS_SAMPLE_SECONDS = 0.02


class PeakRss:
    """Context manager that records the peak RSS of this process, optionally with children.

    Attributes:
        peak: Largest RSS sum seen, in bytes, after the ``with`` block has ended.
        child_pids: Ids of the child processes seen during sampling (empty without children).
    """

    def __init__(
        self, interval: float = RSS_SAMPLE_SECONDS, *, include_children: bool = False
    ) -> None:
        self._process = psutil.Process()
        self._interval = interval
        self._include_children = include_children
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self.peak = 0
        self.child_pids: set[int] = set()

    def __enter__(self) -> PeakRss:
        self.peak = self._current()
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join()
        self.peak = max(self.peak, self._current())

    def _current(self) -> int:
        total: int = self._process.memory_info().rss
        if self._include_children:
            total += self._children_rss()
        return total

    def _children_rss(self) -> int:
        """RSS of the live children; a child that exits while being read is skipped."""
        total = 0
        for child in self._process.children(recursive=True):
            try:
                total += child.memory_info().rss
            except psutil.Error:  # exited, or not readable: it is not counted
                continue
            self.child_pids.add(child.pid)
        return total

    def _sample(self) -> None:
        while not self._stop.wait(self._interval):
            self.peak = max(self.peak, self._current())
