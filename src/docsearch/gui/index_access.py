"""Access to the index for the indexer controls of the desktop app (M5-T01).

Each call opens the index only when its file exists (the GUI never creates it just by looking) and
closes it again. The indexer process controller in ``container`` gets these as its callbacks.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.index.db import IndexConnection
from docsearch.services.daemon import (
    DaemonState,
    clear_stop,
    daemon_state,
    request_stop,
    request_wake,
)
from docsearch.services.indexing import open_default_index
from docsearch.services.status import default_index_exists


def _with_existing_index[T](action: Callable[[IndexConnection], T], missing: T) -> T:
    """Run ``action`` on the index connection; return ``missing`` when no index file exists."""
    if not default_index_exists():
        return missing
    conn = open_default_index()
    try:
        return action(conn)
    finally:
        conn.close()


def _current_daemon_state() -> DaemonState:
    return _with_existing_index(daemon_state, DaemonState.STOPPED)


def _request_stop() -> None:
    _with_existing_index(request_stop, None)


def _clear_stop() -> None:
    _with_existing_index(clear_stop, None)


def _request_wake() -> None:
    _with_existing_index(request_wake, None)
