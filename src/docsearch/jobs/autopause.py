"""Pause the OCR workers on battery or a busy CPU, and resume when that clears (M6-T04).

The policy (``AutoPause``) makes no OS calls: the power reading and the clock are injected.
A pause needs two busy samples in a row, so one spike does not stop the workers. The policy
only ever changes a state it paused itself: a pause made by the user (state ``paused`` without
our mark) is kept, and a ``stopped`` state is never changed.

``AutoPauseRunner`` runs the policy on a thread with its own index connection, because the
OCR pass blocks the daemon's main thread while it reads pages.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from docsearch.common.errors import DocSearchError
from docsearch.index.db import IndexConnection
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.platform.power import PowerState

log = logging.getLogger(__name__)

BUSY_SAMPLES_TO_PAUSE = 2
DEFAULT_INTERVAL = 10.0
TICK_SECONDS = 1.0


class AutoPause:
    """The auto-pause policy. Call :meth:`tick` regularly; it samples once per ``interval``."""

    def __init__(
        self,
        control: OcrControl,
        read_state: Callable[[], PowerState],
        *,
        cpu_limit: float,
        clock: Callable[[], float],
        interval: float = DEFAULT_INTERVAL,
    ) -> None:
        self._control = control
        self._read_state = read_state
        self._cpu_limit = cpu_limit
        self._clock = clock
        self._interval = interval
        self._next_sample: float | None = None
        self._busy_streak = 0
        self._paused_by_us = False
        self._hands_off = False

    @property
    def paused_by_us(self) -> bool:
        """True while the workers are paused by this policy and not by the user."""
        return self._paused_by_us

    def tick(self) -> None:
        """Take a sample when the interval has passed, then apply the policy to it."""
        now = self._clock()
        if self._next_sample is not None and now < self._next_sample:
            return
        self._next_sample = now + self._interval
        busy = self._is_busy(self._read_state())
        self._busy_streak = self._busy_streak + 1 if busy else 0
        self._apply(busy)

    def release(self) -> None:
        """Resume the workers when this policy paused them and they are still paused.

        Called when the daemon stops, so a later start does not find a pause nobody made.
        """
        if self._paused_by_us and self._control.get_state() is OcrRunState.PAUSED:
            self._control.set_state(OcrRunState.RUN)
            log.info("auto-pause released: OCR workers resumed")
        self._paused_by_us = False

    def _is_busy(self, state: PowerState) -> bool:
        return state.on_battery or state.cpu_percent >= self._cpu_limit

    def _apply(self, busy: bool) -> None:
        current = self._control.get_state()
        if current is OcrRunState.STOPPED:
            self._paused_by_us = False
            self._hands_off = False
            return
        if self._paused_by_us:
            self._resume_if_ours(current, busy)
            return
        if self._hands_off:
            # The user resumed during an auto-pause: leave the workers alone until the
            # conditions clear once.
            self._hands_off = busy
            return
        if current is OcrRunState.RUN and self._busy_streak >= BUSY_SAMPLES_TO_PAUSE:
            self._control.set_state(OcrRunState.PAUSED)
            self._paused_by_us = True
            log.info("auto-pause: OCR workers paused (battery or busy CPU)")

    def _resume_if_ours(self, current: OcrRunState, busy: bool) -> None:
        if current is OcrRunState.RUN:
            # Someone else resumed the workers; that decision stands until the conditions clear.
            self._paused_by_us = False
            self._hands_off = busy
            return
        if not busy:
            self._control.set_state(OcrRunState.RUN)
            self._paused_by_us = False
            log.info("auto-pause: OCR workers resumed")


class AutoPauseRunner:
    """Runs :class:`AutoPause` on its own thread with its own connection.

    ``start`` opens the connection in the thread's life, ``stop`` ends the loop, releases any
    pause this runner made and waits for the thread. Errors are logged by class name only.
    """

    def __init__(
        self,
        connect: Callable[[], IndexConnection],
        read_state: Callable[[], PowerState],
        *,
        cpu_limit: float,
        clock: Callable[[], float] = time.monotonic,
        interval: float = DEFAULT_INTERVAL,
    ) -> None:
        self._connect = connect
        self._read_state = read_state
        self._cpu_limit = cpu_limit
        self._clock = clock
        self._interval = interval
        self._halt = threading.Event()
        self._thread = threading.Thread(target=self._run, name="docsearch-autopause")

    def start(self) -> None:
        """Start sampling; the first sample happens at once."""
        self._thread.daemon = True
        self._thread.start()

    def stop(self) -> None:
        """Stop sampling, resume a pause this runner made, and wait for the thread to end."""
        self._halt.set()
        if self._thread.is_alive():
            self._thread.join(timeout=TICK_SECONDS * 10)

    def _run(self) -> None:
        conn = self._connect()
        try:
            policy = AutoPause(
                OcrControl(conn),
                self._read_state,
                cpu_limit=self._cpu_limit,
                clock=self._clock,
                interval=self._interval,
            )
            self._loop(policy)
            _release_quietly(policy)
        finally:
            conn.close()

    def _loop(self, policy: AutoPause) -> None:
        while not self._halt.is_set():
            _tick_quietly(policy)
            self._halt.wait(TICK_SECONDS)


def _tick_quietly(policy: AutoPause) -> None:
    try:
        policy.tick()
    except DocSearchError as exc:
        log.warning("auto-pause check failed: %s", type(exc).__name__)


def _release_quietly(policy: AutoPause) -> None:
    try:
        policy.release()
    except DocSearchError as exc:
        log.warning("auto-pause release failed: %s", type(exc).__name__)
