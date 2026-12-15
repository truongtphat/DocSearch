"""Rate limit for tool calls: a sliding window over the ``tools/call`` requests (M12-T03)."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from typing import Final

DEFAULT_MAX_CALLS: Final = 30
DEFAULT_WINDOW_SECONDS: Final = 10.0


class CallRateLimiter:
    """Allows at most ``max_calls`` calls in any ``window_seconds``.

    A refused call is not counted.
    """

    def __init__(
        self,
        max_calls: int = DEFAULT_MAX_CALLS,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_calls = max_calls
        self._window = window_seconds
        self._clock = clock
        self._times: deque[float] = deque()

    def allow(self) -> bool:
        """True and the call is counted, or False when the window is full."""
        now = self._clock()
        cutoff = now - self._window
        while self._times and self._times[0] <= cutoff:
            self._times.popleft()
        if len(self._times) >= self._max_calls:
            return False
        self._times.append(now)
        return True
