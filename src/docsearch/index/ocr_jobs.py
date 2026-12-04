"""SQL for the ``ocr_jobs`` table: the persistent per-page OCR queue (migrations 0002 and 0005).

Every statement that touches ``ocr_jobs`` lives here. ``jobs/queue.py`` decides the
policy (lease length, retry limit, clock) and passes the values in.

A job is identified by ``(file_id, page)``. ``attempts`` is the fencing token: a worker
may complete, fail or extend a job only while the stored ``attempts`` still equals the
value it claimed with. A worker whose lease expired and whose job was re-claimed therefore
cannot overwrite the newer claim.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from docsearch.domain.models import JobCounts, OcrJob
from docsearch.index.codec import to_db_time
from docsearch.index.unit_of_work import UnitOfWork

LEASE_EXPIRED = "lease-expired"


class OcrJobRepository:
    """Rows of ``ocr_jobs``. Each method is one statement, except :meth:`claim_next`."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def insert_pages(self, file_id: int, pages: Iterable[int], priority: int) -> int:
        """Add ``pending`` jobs for ``pages``; existing jobs are left alone. Return rows added."""
        with UnitOfWork(self._conn):
            cursor = self._conn.executemany(
                "INSERT OR IGNORE INTO ocr_jobs (file_id, page, priority) VALUES (?, ?, ?)",
                ((file_id, page, priority) for page in pages),
            )
            return max(cursor.rowcount, 0)

    def claim_next(
        self,
        worker: str,
        now: datetime,
        lease_until: datetime,
        max_attempts: int,
    ) -> OcrJob | None:
        """Recover expired leases, then claim the first pending job in one transaction.

        Order: lowest ``priority``, then ``file_id``, then ``page``. Returns ``None`` when
        no job is pending.
        """
        with UnitOfWork(self._conn):
            self._recover(now, max_attempts)
            row = self._conn.execute(
                "SELECT file_id, page, attempts, priority FROM ocr_jobs "
                "WHERE state = 'pending' ORDER BY priority, file_id, page LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            file_id, page = int(row[0]), int(row[1])
            attempts = int(row[2]) + 1
            self._conn.execute(
                "UPDATE ocr_jobs SET state = 'running', worker = ?, lease_until = ?, "
                "attempts = ? WHERE file_id = ? AND page = ?",
                (worker, to_db_time(lease_until), attempts, file_id, page),
            )
            return OcrJob(file_id=file_id, page=page, attempts=attempts, priority=int(row[3]))

    def heartbeat(self, job: OcrJob, lease_until: datetime) -> bool:
        """Extend the lease of the claimed ``job``. False when the claim is no longer ours."""
        cursor = self._conn.execute(
            "UPDATE ocr_jobs SET lease_until = ? "
            "WHERE file_id = ? AND page = ? AND state = 'running' AND attempts = ?",
            (to_db_time(lease_until), job.file_id, job.page, job.attempts),
        )
        return cursor.rowcount == 1

    def complete(self, job: OcrJob, done_at: datetime) -> bool:
        """Mark the claimed ``job`` done at ``done_at``. False when the claim is no longer ours."""
        cursor = self._conn.execute(
            "UPDATE ocr_jobs SET state = 'done', lease_until = NULL, worker = NULL, error = NULL, "
            "done_at = ? WHERE file_id = ? AND page = ? AND state = 'running' AND attempts = ?",
            (to_db_time(done_at), job.file_id, job.page, job.attempts),
        )
        return cursor.rowcount == 1

    def done_since(self, since: datetime) -> int:
        """Return how many jobs were completed at or after ``since``."""
        row = self._conn.execute(
            "SELECT COUNT(*) FROM ocr_jobs WHERE state = 'done' AND done_at >= ?",
            (to_db_time(since),),
        ).fetchone()
        return int(row[0])

    def fail(self, job: OcrJob, error: str, *, final: bool) -> bool:
        """Return the claimed ``job`` to pending, or mark it failed when ``final``.

        False when the claim is no longer ours.
        """
        state = "failed" if final else "pending"
        cursor = self._conn.execute(
            "UPDATE ocr_jobs SET state = ?, lease_until = NULL, worker = NULL, error = ? "
            "WHERE file_id = ? AND page = ? AND state = 'running' AND attempts = ?",
            (state, error, job.file_id, job.page, job.attempts),
        )
        return cursor.rowcount == 1

    def recover_expired(self, now: datetime, max_attempts: int) -> int:
        """Return running jobs whose lease has passed to the queue; return how many."""
        return self._recover(now, max_attempts)

    def cancel_file(self, file_id: int) -> int:
        """Delete the pending and running jobs of ``file_id``; return how many were deleted."""
        cursor = self._conn.execute(
            "DELETE FROM ocr_jobs WHERE file_id = ? AND state IN ('pending', 'running')",
            (file_id,),
        )
        return max(cursor.rowcount, 0)

    def discard_file(self, file_id: int) -> int:
        """Delete every job of ``file_id``, any state; return how many were deleted.

        Used when the file's pages are replaced: its done jobs describe the old version.
        """
        cursor = self._conn.execute("DELETE FROM ocr_jobs WHERE file_id = ?", (file_id,))
        return max(cursor.rowcount, 0)

    def is_queued(self, file_id: int, page: int) -> bool:
        """Return True when a job for ``(file_id, page)`` exists in any state."""
        row = self._conn.execute(
            "SELECT 1 FROM ocr_jobs WHERE file_id = ? AND page = ?", (file_id, page)
        ).fetchone()
        return row is not None

    def failed_count(self, file_id: int) -> int:
        """Return how many jobs of ``file_id`` ended ``failed``."""
        row = self._conn.execute(
            "SELECT COUNT(*) FROM ocr_jobs WHERE file_id = ? AND state = 'failed'", (file_id,)
        ).fetchone()
        return int(row[0])

    def done_without_text(self) -> list[OcrJob]:
        """Return ``done`` jobs that have no stored OCR page (their result was lost)."""
        rows = self._conn.execute(
            "SELECT j.file_id, j.page, j.attempts, j.priority FROM ocr_jobs j "
            "WHERE j.state = 'done' AND NOT EXISTS ("
            "SELECT 1 FROM pages p WHERE p.file_id = j.file_id AND p.number = j.page "
            "AND p.source = 'ocr')"
        ).fetchall()
        return [
            OcrJob(
                file_id=int(row[0]), page=int(row[1]), attempts=int(row[2]), priority=int(row[3])
            )
            for row in rows
        ]

    def set_state(self, job: OcrJob, state: str, error: str | None) -> None:
        """Force ``job`` into ``state`` (``pending`` or ``failed``) with an optional error code."""
        self._conn.execute(
            "UPDATE ocr_jobs SET state = ?, error = ?, lease_until = NULL, worker = NULL "
            "WHERE file_id = ? AND page = ?",
            (state, error, job.file_id, job.page),
        )

    def file_path(self, file_id: int) -> Path | None:
        """Return the stored path of ``file_id``, or ``None`` when the file is gone."""
        row = self._conn.execute("SELECT path FROM files WHERE id = ?", (file_id,)).fetchone()
        return None if row is None else Path(str(row[0]))

    def counts(self) -> JobCounts:
        """Return the number of jobs in each state."""
        totals = dict(
            self._conn.execute("SELECT state, COUNT(*) FROM ocr_jobs GROUP BY state").fetchall()
        )
        return JobCounts(
            pending=int(totals.get("pending", 0)),
            running=int(totals.get("running", 0)),
            done=int(totals.get("done", 0)),
            failed=int(totals.get("failed", 0)),
        )

    def has_jobs(self, file_id: int) -> bool:
        """Return True when ``file_id`` has at least one job in any state."""
        row = self._conn.execute(
            "SELECT 1 FROM ocr_jobs WHERE file_id = ? LIMIT 1", (file_id,)
        ).fetchone()
        return row is not None

    def remaining(self, file_id: int) -> int:
        """Return how many jobs of ``file_id`` are still pending or running."""
        row = self._conn.execute(
            "SELECT COUNT(*) FROM ocr_jobs WHERE file_id = ? AND state IN ('pending', 'running')",
            (file_id,),
        ).fetchone()
        return int(row[0])

    def _recover(self, now: datetime, max_attempts: int) -> int:
        cursor = self._conn.execute(
            "UPDATE ocr_jobs SET state = CASE WHEN attempts >= ? THEN 'failed' ELSE 'pending' END, "
            "lease_until = NULL, worker = NULL, "
            "error = CASE WHEN attempts >= ? THEN ? ELSE error END "
            "WHERE state = 'running' AND lease_until < ?",
            (max_attempts, max_attempts, LEASE_EXPIRED, to_db_time(now)),
        )
        return max(cursor.rowcount, 0)
