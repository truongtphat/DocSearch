"""SQLite connection factory for ``index.db``: sets the pragmas from architecture section 4.

Connections use autocommit (``isolation_level=None``) so that transactions are always
explicit: the caller (or the migrator) decides where a transaction begins and ends.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError

PRAGMAS: Sequence[str] = (
    "PRAGMA journal_mode = WAL",
    "PRAGMA synchronous = NORMAL",
    "PRAGMA busy_timeout = 5000",
    "PRAGMA foreign_keys = ON",
)


class IndexDatabaseError(DocSearchError):
    """The index database cannot be opened or configured."""


# An open connection to ``index.db``. Services name the type through this alias so that only
# ``index/`` imports ``sqlite3`` (architecture section 1).
IndexConnection = sqlite3.Connection


def connect(path: Path) -> sqlite3.Connection:
    """Open the index database at ``path`` with the standard pragmas applied.

    The parent folder must already exist. ``":memory:"`` is accepted for tests.
    """
    try:
        conn = sqlite3.connect(str(path), isolation_level=None)
    except sqlite3.Error as exc:
        raise IndexDatabaseError("cannot open index database", path=path) from exc
    try:
        apply_pragmas(conn)
    except sqlite3.Error as exc:
        conn.close()
        raise IndexDatabaseError("cannot configure index database", path=path) from exc
    return conn


def apply_pragmas(conn: sqlite3.Connection) -> None:
    """Run every pragma in :data:`PRAGMAS` on ``conn``."""
    for pragma in PRAGMAS:
        conn.execute(pragma)
