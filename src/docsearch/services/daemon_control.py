"""The control-table plumbing of the indexer daemon (M5-T01): one connection per read or write.

Split out of ``daemon.py``, which keeps the loop. The keys are the ones the desktop app shares.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.index.control import DAEMON_KEY, WAKE_KEY, read_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.services.daemon_state import STOP_VALUE, WAKE_VALUE


class ControlTable:
    """Reads and writes ``control`` keys through a fresh connection each time."""

    def __init__(self, connect: Callable[[], IndexConnection]) -> None:
        self._connect = connect

    def read(self, key: str) -> str | None:
        """The stored value of ``key``, or None."""
        conn = self._connect()
        try:
            return read_control(conn, key)
        finally:
            conn.close()

    def write(self, key: str, value: str) -> None:
        """Store ``value`` under ``key``."""
        conn = self._connect()
        try:
            write_control(conn, key, value)
        finally:
            conn.close()

    def stop_requested(self) -> bool:
        """True when the control key ``daemon`` says ``stop``."""
        return self.read(DAEMON_KEY) == STOP_VALUE

    def wake_requested(self) -> bool:
        """True when a wake request ("Update now") is waiting."""
        return self.read(WAKE_KEY) == WAKE_VALUE
