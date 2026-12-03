"""Wall-clock timing for logs and benchmarks."""

from __future__ import annotations

import time
from types import TracebackType


class Stopwatch:
    """Context manager measuring elapsed seconds with ``time.perf_counter``.

    ``elapsed`` is valid inside the block (time so far) and after it (total time).
    It is 0.0 before the block is entered.
    """

    def __init__(self) -> None:
        self._start: float | None = None
        self._end: float | None = None

    def __enter__(self) -> Stopwatch:
        self._start = time.perf_counter()
        self._end = None
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._end = time.perf_counter()

    @property
    def elapsed(self) -> float:
        """Seconds elapsed since entering the block (frozen once the block exits)."""
        if self._start is None:
            return 0.0
        end = self._end if self._end is not None else time.perf_counter()
        return end - self._start
