"""The state of the indexer daemon in the ``control`` table, and requests to it (M5-T01).

The desktop app, the nightly run and the daemon share these keys and nothing else. Split out of
``daemon.py``, which re-exports the names.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from enum import StrEnum

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import DaemonActivity
from docsearch.index.control import (
    ACTIVITY_KEY,
    DAEMON_KEY,
    HEARTBEAT_KEY,
    WAKE_KEY,
    read_control,
    write_control,
)
from docsearch.index.db import IndexConnection
from docsearch.services.indexing import utc_now

log = logging.getLogger("docsearch.services.daemon")

ERROR_KEY = "daemon_error"
RUN_VALUE = "run"
WAKE_VALUE = "1"
STOP_VALUE = "stop"
STOPPED_VALUE = "stopped"
HEARTBEAT_MAX_AGE = timedelta(seconds=15)
HEARTBEAT_SECONDS = 1.0


class DaemonState(StrEnum):
    """What the GUI shows about the indexer process."""

    RUNNING = "running"
    IDLE = "idle"
    STOPPED = "stopped"


class Heartbeat:
    """Writes ``daemon_heartbeat`` (UTC ISO time) every ``interval`` seconds from a thread."""

    def __init__(self, connect: Callable[[], IndexConnection], interval: float) -> None:
        self._connect = connect
        self._interval = interval
        self._halt = threading.Event()
        self._thread = threading.Thread(target=self._beat_loop, name="docsearch-heartbeat")

    def start(self) -> None:
        """Start beating; the first beat happens at once."""
        self._thread.daemon = True
        self._thread.start()

    def stop(self) -> None:
        """Stop beating and wait for the thread to end."""
        self._halt.set()
        self._thread.join(timeout=self._interval * 10)

    def _beat_loop(self) -> None:
        while True:
            try:
                self._beat()
            except DocSearchError as exc:
                log.warning("heartbeat write failed: %s", type(exc).__name__)
            if self._halt.wait(self._interval):
                return

    def _beat(self) -> None:
        conn = self._connect()
        try:
            write_control(conn, HEARTBEAT_KEY, utc_now().isoformat())
        finally:
            conn.close()


def request_stop(conn: IndexConnection) -> None:
    """Ask the running daemon to stop; it notices within one slice and writes ``stopped``."""
    write_control(conn, DAEMON_KEY, STOP_VALUE)


def request_wake(conn: IndexConnection) -> None:
    """Ask an idle daemon to start its next pass now ("Update now", M5-T07)."""
    write_control(conn, WAKE_KEY, WAKE_VALUE)


def clear_stop(conn: IndexConnection) -> None:
    """Forget an earlier stop request before a new daemon is started."""
    write_control(conn, DAEMON_KEY, RUN_VALUE)


def daemon_state(conn: IndexConnection, now: datetime | None = None) -> DaemonState:
    """RUNNING or IDLE while the heartbeat is fresh, otherwise STOPPED (treated as dead)."""
    moment = utc_now() if now is None else now
    value = read_control(conn, DAEMON_KEY)
    if value == STOPPED_VALUE or not _heartbeat_fresh(conn, moment):
        return DaemonState.STOPPED
    if value == STOP_VALUE:
        return DaemonState.RUNNING
    if read_control(conn, ACTIVITY_KEY) == DaemonActivity.IDLE:
        return DaemonState.IDLE
    return DaemonState.RUNNING


def _heartbeat_fresh(conn: IndexConnection, now: datetime) -> bool:
    raw = read_control(conn, HEARTBEAT_KEY)
    if raw is None:
        return False
    try:
        beat = datetime.fromisoformat(raw)
    except ValueError:
        return False
    if beat.tzinfo is None:
        return False
    return now - beat <= HEARTBEAT_MAX_AGE
