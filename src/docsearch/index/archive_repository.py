"""SQL for the ``archive_extractions`` table (migration 0007, M9-T08, D-073).

Every statement that touches ``archive_extractions`` lives here. Methods take and return
domain values. Paths are stored as text; timestamps are ISO-8601 UTC (``index/codec.py``).
Writes run on the open transaction of their connection (``UnitOfWork`` opens it).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

from docsearch.domain.archives import ArchiveRecord, ArchiveState
from docsearch.domain.enums import FailureReason
from docsearch.index.codec import from_db_time, to_db_time

_COLUMNS = (
    "archive_path, size, mtime_ns, hash, target_path, state, reason, files, bytes, updated_at"
)
_UPSERT = (
    f"INSERT INTO archive_extractions ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ON CONFLICT(archive_path) DO UPDATE SET size = excluded.size, mtime_ns = excluded.mtime_ns, "
    "hash = excluded.hash, target_path = excluded.target_path, state = excluded.state, "
    "reason = excluded.reason, files = excluded.files, bytes = excluded.bytes, "
    "updated_at = excluded.updated_at"
)


def _record_from_row(row: Sequence[object]) -> ArchiveRecord:
    reason = None if row[6] is None else FailureReason(str(row[6]))
    digest = None if row[3] is None else str(row[3])
    return ArchiveRecord(
        archive_path=Path(str(row[0])),
        size=int(str(row[1])),
        mtime_ns=int(str(row[2])),
        hash=digest,
        target_path=Path(str(row[4])),
        state=ArchiveState(str(row[5])),
        reason=reason,
        files=int(str(row[7])),
        bytes=int(str(row[8])),
        updated_at=from_db_time(str(row[9])),
    )


class ArchiveExtractionRepository:
    """Rows of ``archive_extractions``. Runs on the connection's open transaction."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self, path: Path) -> ArchiveRecord | None:
        """The record of the archive at ``path``, or ``None`` when it was never recorded."""
        row = self._conn.execute(
            f"SELECT {_COLUMNS} FROM archive_extractions WHERE archive_path = ?", (str(path),)
        ).fetchone()
        return None if row is None else _record_from_row(tuple(row))

    def upsert(self, record: ArchiveRecord) -> None:
        """Insert the record, or replace the row of the same archive path."""
        self._conn.execute(
            _UPSERT,
            (
                str(record.archive_path),
                record.size,
                record.mtime_ns,
                record.hash,
                str(record.target_path),
                str(record.state),
                None if record.reason is None else str(record.reason),
                record.files,
                record.bytes,
                to_db_time(record.updated_at),
            ),
        )

    def counts_by_state(self) -> dict[ArchiveState, int]:
        """How many archives are recorded in each state."""
        counts = dict.fromkeys(ArchiveState, 0)
        rows = self._conn.execute(
            "SELECT state, COUNT(*) FROM archive_extractions GROUP BY state"
        ).fetchall()
        for state, count in rows:
            counts[ArchiveState(str(state))] = int(str(count))
        return counts
