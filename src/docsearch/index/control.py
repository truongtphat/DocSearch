"""SQL for the ``control`` table: run flags shared between processes (migration 0003).

Every statement that touches ``control`` lives here. ``jobs/control.py`` maps the values
to the states it understands.
"""

from __future__ import annotations

import sqlite3


def read_control(conn: sqlite3.Connection, key: str) -> str | None:
    """Return the stored value of ``key``, or ``None`` when no row exists."""
    row = conn.execute("SELECT value FROM control WHERE key = ?", (key,)).fetchone()
    return None if row is None else str(row[0])


def write_control(conn: sqlite3.Connection, key: str, value: str) -> None:
    """Store ``value`` under ``key``, replacing any earlier value."""
    conn.execute(
        "INSERT INTO control (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
