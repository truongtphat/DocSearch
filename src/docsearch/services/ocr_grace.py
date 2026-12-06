"""Wait for OCR results still on their way to the parent process (M8-T18, D-040).

A worker marks its job ``done`` just before its result reaches the parent. So when the queue
first looks drained, a result may still be in transit. Pass 2 must not re-queue that job
(the page would be OCR'd twice) until no result has arrived for ``RESULT_GRACE_SECONDS``.
Only the injected sleep is used for timing, so tests run fast and deterministically.
"""

from __future__ import annotations

from collections.abc import Callable

RESULT_GRACE_SECONDS = 2.0  # a worker marks its job done just before its result reaches the parent


def wait_for_in_flight(
    take_results: Callable[[], int],
    sleep: Callable[[float], None],
    poll_seconds: float,
    grace_seconds: float = RESULT_GRACE_SECONDS,
) -> int:
    """Poll until no result has arrived for ``grace_seconds``; return the results stored meanwhile.

    ``take_results`` stores the results ready now and returns how many were stored. Every
    poll sleeps ``poll_seconds`` through ``sleep``; a poll that stored nothing counts as quiet.
    """
    quiet_needed = max(1, round(grace_seconds / poll_seconds))
    quiet = 0
    stored = 0
    while quiet < quiet_needed:
        sleep(poll_seconds)
        got = take_results()
        stored += got
        quiet = 0 if got else quiet + 1
    return stored
