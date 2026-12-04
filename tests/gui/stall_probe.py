"""Measures how long the Qt event loop goes without running a timer (M5-T11).

A ``QTimer`` ticks every ``interval_ms``. The probe keeps the time of each tick. A gap between two
ticks that is longer than the interval means the event loop was busy (or blocked) for that long;
the stall is the gap minus the interval. The probe needs a running ``QApplication`` and records
nothing about the UI itself, so it can run in any window test.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QTimer

DEFAULT_INTERVAL_MS = 10
MS_PER_SECOND = 1000.0


class StallProbe:
    """Records the gaps between the ticks of a ``QTimer`` on the UI thread.

    ``clock`` is injectable so the arithmetic can be tested without real waiting.
    """

    def __init__(
        self,
        interval_ms: int = DEFAULT_INTERVAL_MS,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._interval_ms = interval_ms
        self._clock = clock
        self._timer: QTimer | None = None
        self._started_at = 0.0
        self._last_tick = 0.0
        # (time of the tick, gap since the previous tick in seconds)
        self._gaps: list[tuple[float, float]] = []

    def start(self) -> None:
        """Start ticking. The first gap is measured from this moment."""
        self._started_at = self._clock()
        self._last_tick = self._started_at
        self._gaps = []
        timer = QTimer()
        timer.setInterval(self._interval_ms)
        timer.timeout.connect(self._tick)
        self._timer = timer
        timer.start()

    def stop(self) -> None:
        """Stop ticking and release the timer."""
        if self._timer is None:
            return
        self._timer.stop()
        self._timer.deleteLater()
        self._timer = None

    def _tick(self) -> None:
        now = self._clock()
        self._gaps.append((now, now - self._last_tick))
        self._last_tick = now

    def max_stall_ms(self, skip_first_seconds: float = 0.0) -> float:
        """The largest gap minus the interval, in milliseconds (0.0 when there is no gap).

        Gaps whose tick came within ``skip_first_seconds`` of ``start`` are left out, so a
        warm-up (first show, layout) does not count.
        """
        cutoff = self._started_at + skip_first_seconds
        gaps = [gap for tick, gap in self._gaps if tick >= cutoff]
        if not gaps:
            return 0.0
        return max(0.0, max(gaps) * MS_PER_SECOND - self._interval_ms)

    @property
    def tick_count(self) -> int:
        """How many ticks were recorded since ``start``."""
        return len(self._gaps)
