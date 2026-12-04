"""Bookkeeping repositories: ``failures`` (paths that could not be indexed) and ``runs``.

Document text never reaches these tables: ``detail`` holds short technical notes only.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason, RunKind
from docsearch.domain.models import FailureRecord, RunSummary
from docsearch.index.codec import from_db_time, inserted_row_id, to_db_time
from docsearch.index.db import IndexDatabaseError


class FailureRepository:
    """Rows of ``failures``: one per path that could not be indexed.

    ``detail`` must never contain document text.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def record(
        self,
        path: Path,
        reason: FailureReason,
        when: datetime,
        *,
        detail: str | None = None,
        file_id: int | None = None,
    ) -> None:
        """Record a failure for ``path``; a repeated failure bumps ``retry_count``."""
        stamp = to_db_time(when)
        self._conn.execute(
            "INSERT INTO failures (file_id, path, reason, detail, first_seen, last_seen, "
            "retry_count) VALUES (?, ?, ?, ?, ?, ?, 0) "
            "ON CONFLICT(path) DO UPDATE SET file_id = excluded.file_id, "
            "reason = excluded.reason, detail = excluded.detail, "
            "last_seen = excluded.last_seen, retry_count = failures.retry_count + 1",
            (file_id, str(path), str(reason), detail, stamp, stamp),
        )

    def get(self, path: Path) -> FailureRecord | None:
        """Return the failure recorded for ``path``, or ``None``."""
        row = self._conn.execute(
            "SELECT path, reason, first_seen, last_seen, detail, retry_count, file_id "
            "FROM failures WHERE path = ?",
            (str(path),),
        ).fetchone()
        if row is None:
            return None
        return FailureRecord(
            path=Path(str(row[0])),
            reason=FailureReason(str(row[1])),
            first_seen=from_db_time(str(row[2])),
            last_seen=from_db_time(str(row[3])),
            detail=None if row[4] is None else str(row[4]),
            retry_count=int(str(row[5])),
            file_id=None if row[6] is None else int(str(row[6])),
        )

    def clear(self, path: Path) -> bool:
        """Remove the failure of ``path`` (after a successful index); return True if one existed."""
        cursor = self._conn.execute("DELETE FROM failures WHERE path = ?", (str(path),))
        return cursor.rowcount > 0


class RunRepository:
    """Rows of ``runs``: one per indexing run, with its counters."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def start(self, kind: RunKind, started: datetime) -> int:
        """Open a run and return its id."""
        cursor = self._conn.execute(
            "INSERT INTO runs (kind, started) VALUES (?, ?)", (str(kind), to_db_time(started))
        )
        return inserted_row_id(cursor)

    def finish(self, run_id: int, summary: RunSummary) -> None:
        """Store the end time and counters of run ``run_id``.

        ``summary.finished`` must be set. ``summary.touched`` is not stored: the ``runs``
        table has no column for it (architecture section 4).
        """
        if summary.finished is None:
            raise ValueError("finish needs a summary with an end time")
        cursor = self._conn.execute(
            "UPDATE runs SET finished = ?, new = ?, changed = ?, deleted = ?, moved = ?, "
            "failed = ? WHERE id = ?",
            (
                to_db_time(summary.finished),
                summary.new,
                summary.changed,
                summary.deleted,
                summary.moved,
                summary.failed,
                run_id,
            ),
        )
        if cursor.rowcount != 1:
            raise IndexDatabaseError(f"run {run_id} is not in the index")

    def latest(self) -> RunSummary | None:
        """Return the newest run as a summary, or ``None`` when no run was ever started."""
        row = self._conn.execute("SELECT MAX(id) FROM runs").fetchone()
        if row is None or row[0] is None:
            return None
        return self.get(int(str(row[0])))

    def recent(self, limit: int) -> tuple[RunSummary, ...]:
        """Return up to ``limit`` newest runs, newest first."""
        rows = self._conn.execute("SELECT id FROM runs ORDER BY id DESC LIMIT ?", (limit,))
        runs = (self.get(int(str(row[0]))) for row in rows.fetchall())
        return tuple(run for run in runs if run is not None)

    def get(self, run_id: int) -> RunSummary | None:
        """Return run ``run_id`` as a summary (``touched`` is always 0), or ``None``."""
        row = self._conn.execute(
            "SELECT kind, started, finished, new, changed, deleted, moved, failed "
            "FROM runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        return RunSummary(
            kind=RunKind(str(row[0])),
            started=from_db_time(str(row[1])),
            finished=None if row[2] is None else from_db_time(str(row[2])),
            new=int(str(row[3])),
            changed=int(str(row[4])),
            deleted=int(str(row[5])),
            moved=int(str(row[6])),
            failed=int(str(row[7])),
        )
