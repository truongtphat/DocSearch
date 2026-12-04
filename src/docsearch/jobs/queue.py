"""Persistent per-page OCR job queue over ``ocr_jobs``.

Policy lives here: lease length, retry limit and the clock. SQL lives in ``index/ocr_jobs.py``.
Small files first: callers enqueue with ``priority`` = the file's page count, so the
lowest-priority-value job (the smallest file) is claimed first; ties go by file, then page.

Error strings passed to :meth:`OcrJobQueue.fail` are stored as-is. They must hold reason
codes or exception class names only, never document text.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.models import JobCounts, OcrJob
from docsearch.index.db import IndexConnection
from docsearch.index.ocr_jobs import OcrJobRepository


class LeaseLostError(DocSearchError):
    """The job was re-claimed (its lease expired) or removed; this worker's claim is void."""


class Clock(Protocol):
    """Source of the current time. Tests pass a fake clock."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware datetime."""
        ...


class SystemClock:
    """The real clock, in UTC."""

    def now(self) -> datetime:
        """Return the current UTC time."""
        return datetime.now(UTC)


def _checked_pages(pages: Iterable[int]) -> Iterator[int]:
    for page in pages:
        if page < 1:
            raise ValueError(f"page numbers start at 1, got {page}")
        yield page


class OcrJobQueue:
    """Add, claim, complete and retry OCR jobs. Safe across processes sharing one database."""

    def __init__(
        self,
        conn: IndexConnection,
        clock: Clock,
        *,
        lease_seconds: int = 120,
        max_attempts: int = 3,
    ) -> None:
        if lease_seconds < 1:
            raise ValueError("lease_seconds must be at least 1")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._repo = OcrJobRepository(conn)
        self._clock = clock
        self._lease = timedelta(seconds=lease_seconds)
        self._max_attempts = max_attempts

    def enqueue(self, file_id: int, pages: Iterable[int], priority: int) -> int:
        """Queue ``pages`` of ``file_id``. Already-queued pages are skipped; return rows added."""
        return self._repo.insert_pages(file_id, _checked_pages(pages), priority)

    def claim(self, worker: str) -> OcrJob | None:
        """Claim the next pending job for ``worker`` under a lease, or return ``None``.

        Expired leases are recovered first, so a crashed worker's job becomes claimable
        again without a separate call.
        """
        now = self._clock.now()
        return self._repo.claim_next(worker, now, now + self._lease, self._max_attempts)

    def heartbeat(self, job: OcrJob) -> None:
        """Extend the lease of ``job``. Raise :class:`LeaseLostError` if the claim is gone."""
        if not self._repo.heartbeat(job, self._clock.now() + self._lease):
            raise LeaseLostError("OCR job lease was lost")

    def complete(self, job: OcrJob) -> None:
        """Mark ``job`` done. Raise :class:`LeaseLostError` if the claim is gone."""
        if not self._repo.complete(job):
            raise LeaseLostError("OCR job lease was lost")

    def fail(self, job: OcrJob, error: str) -> bool:
        """Record a failed attempt of ``job``.

        The job goes back to pending while attempts remain. Returns ``True`` only when the
        job is now ``failed`` for good. Raise :class:`LeaseLostError` if the claim is gone.
        """
        final = job.attempts >= self._max_attempts
        if not self._repo.fail(job, error, final=final):
            raise LeaseLostError("OCR job lease was lost")
        return final

    def recover_expired(self) -> int:
        """Return running jobs with a passed lease to pending (or failed); return how many."""
        return self._repo.recover_expired(self._clock.now(), self._max_attempts)

    def cancel_file(self, file_id: int) -> int:
        """Drop the pending and running jobs of ``file_id`` (file changed or deleted)."""
        return self._repo.cancel_file(file_id)

    def counts(self) -> JobCounts:
        """Return the number of jobs in each state."""
        return self._repo.counts()

    def file_path(self, file_id: int) -> Path | None:
        """Return the stored path of ``file_id``, or ``None`` when the file no longer exists."""
        return self._repo.file_path(file_id)

    def remaining(self, file_id: int) -> int:
        """Return how many jobs of ``file_id`` are still pending or running."""
        return self._repo.remaining(file_id)
