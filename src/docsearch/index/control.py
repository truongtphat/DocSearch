"""SQL for the ``control`` table: run flags shared between processes (migration 0003).

Every statement that touches ``control`` lives here. ``jobs/control.py`` maps the values
to the states it understands.
"""

from __future__ import annotations

import sqlite3

# Keys the indexer daemon and the desktop app share (M5-T01, M5-T07).
DAEMON_KEY = "daemon"
ACTIVITY_KEY = "daemon_activity"
HEARTBEAT_KEY = "daemon_heartbeat"
WAKE_KEY = "daemon_wake"
# Keys of the desktop notifications and the morning summary (M5-T09).
SUMMARY_SEEN_KEY = "summary_seen_at"
NOTIFIED_RUN_KEY = "last_notified_run"
PROBLEMS_SEEN_KEY = "problems_seen_id"
# Reason code while OCR cannot run (Tesseract or its language data missing; M13-T17, D-097).
OCR_UNAVAILABLE_KEY = "ocr_unavailable"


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


def delete_control(conn: sqlite3.Connection, key: str) -> None:
    """Remove the stored value of ``key``; nothing happens when no row exists."""
    conn.execute("DELETE FROM control WHERE key = ?", (key,))
