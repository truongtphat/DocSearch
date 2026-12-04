"""State behind the tray icon and the notifications (M5-T09), kept in the index control table.

Three facts are stored: the newest failure row the user has seen in the problem list (so only
newer failures count as "new"), and the run that was last announced by a notification (so no
run is announced twice). The daemon's error key is read here too. Only counts, keys and
technical codes are stored; no paths and no document text.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from docsearch.index.control import NOTIFIED_RUN_KEY, PROBLEMS_SEEN_KEY, read_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.status_queries import failures_after, max_failure_id
from docsearch.services.daemon import ERROR_KEY
from docsearch.services.indexing import open_default_index
from docsearch.services.status import default_index_exists


@dataclass(frozen=True, slots=True)
class AlertState:
    """What the tray needs beyond the status report.

    Attributes:
        new_failures: Failed paths recorded after the problem list was last opened.
        daemon_error: True when the last indexing pass ended with an error.
        notified_run: Key of the last run a notification announced, or ``None``.
    """

    new_failures: int = 0
    daemon_error: bool = False
    notified_run: str | None = None


def run_key(started: datetime) -> str:
    """The key that names one run for "never announced twice": its start time as text."""
    return started.isoformat()


class AlertService:
    """Reads and writes the tray state on ``index.db``. Each call uses its own connection."""

    def __init__(
        self,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        exists: Callable[[], bool] = default_index_exists,
    ) -> None:
        self._connect = connect
        self._exists = exists

    def read(self) -> AlertState:
        """The current alert state; an empty state when no index exists yet."""
        return self._read(_read_state, AlertState())

    def mark_problems_seen(self) -> None:
        """The user opened the problem list: failures recorded so far are no longer new."""
        self._read(_mark_problems_seen, None)

    def mark_run_notified(self, key: str) -> None:
        """Remember that the run ``key`` was announced, so it is never announced again."""
        self._read(lambda conn: write_control(conn, NOTIFIED_RUN_KEY, key), None)

    def _read[T](self, action: Callable[[IndexConnection], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        if not self._exists():
            return empty
        conn = self._connect()
        try:
            return action(conn)
        finally:
            conn.close()


def _read_state(conn: IndexConnection) -> AlertState:
    seen = _as_int(read_control(conn, PROBLEMS_SEEN_KEY))
    return AlertState(
        new_failures=failures_after(conn, seen),
        daemon_error=bool(read_control(conn, ERROR_KEY)),
        notified_run=read_control(conn, NOTIFIED_RUN_KEY),
    )


def _mark_problems_seen(conn: IndexConnection) -> None:
    write_control(conn, PROBLEMS_SEEN_KEY, str(max_failure_id(conn)))


def _as_int(raw: str | None) -> int:
    """A stored number; anything missing or unreadable counts as 0 (every failure is new)."""
    if raw is None:
        return 0
    try:
        return int(raw)
    except ValueError:
        return 0
