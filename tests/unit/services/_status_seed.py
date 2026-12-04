"""Seed a synthetic ``index.db`` for the status tests (M3-T11). All names here are invented.

The seed covers every file state, OCR jobs in four states, two failure reasons and two runs.
The expected counts are the module constants below, so the tests assert the same numbers.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.domain.models import FileRecord, OcrJob, RunSummary
from docsearch.index.bookkeeping import FailureRepository, RunRepository
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue

SEED_NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
SEED_FOLDER = Path("D:\\Synthetic\\Folder")
OCR_PAGES = 5
OCR_DONE = 2
OCR_RUNNING = 1
OCR_FAILED = 1
OCR_PENDING = 1
FAILURES: dict[FailureReason, int] = {FailureReason.ENCRYPTED: 2, FailureReason.LOCKED: 1}
SEED_RATE_PER_MINUTE = 0.4  # two pages completed in the 5-minute window
SEED_ETA_SECONDS = 300  # two pages left (one running, one pending) at 0.4 pages per minute
LAST_RUN_KIND = RunKind.WATCH
LAST_RUN_NEW = 1
LAST_RUN_FAILED = 2


class _SeedClock:
    """Fixed clock: every lease is valid while the seed runs, and ``done_at`` is its moment."""

    def __init__(self, moment: datetime) -> None:
        self._moment = moment

    def now(self) -> datetime:
        """Return the seed moment."""
        return self._moment


def open_seeded(folder: Path, done_at: datetime = SEED_NOW) -> IndexConnection:
    """Create ``folder/index.db`` with the seed rows; OCR completions are stamped ``done_at``."""
    conn = open_migrated_index(folder / "index.db")
    _add_files(conn)
    _add_jobs(conn, done_at)
    _add_failures(conn)
    _add_runs(conn)
    return conn


def _add_files(conn: IndexConnection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(SEED_FOLDER)
    states = [state for state in FileState for _ in range(2 if state is FileState.COMPLETE else 1)]
    for number, state in enumerate(states, start=1):
        files.add(
            root_id,
            FileRecord(
                path=SEED_FOLDER / f"synthetic-{number}.pdf",
                size=100,
                mtime_ns=1,
                kind=FileKind.PDF,
                state=state,
            ),
        )


def _add_jobs(conn: IndexConnection, done_at: datetime) -> None:
    files = FileRepository(conn)
    owner = files.get_by_path(SEED_FOLDER / "synthetic-1.pdf")
    assert owner is not None and owner.id is not None
    queue = OcrJobQueue(conn, _SeedClock(done_at), max_attempts=1)
    queue.enqueue(owner.id, range(1, OCR_PAGES + 1), priority=OCR_PAGES)
    for _ in range(OCR_DONE):
        queue.complete(_claim(queue))
    _claim(queue)  # stays running
    queue.fail(_claim(queue), "timeout")  # one attempt allowed: failed for good


def _claim(queue: OcrJobQueue) -> OcrJob:
    job = queue.claim("seed-worker")
    if job is None:
        raise AssertionError("the seed expected a pending OCR job")
    return job


def _add_failures(conn: IndexConnection) -> None:
    failures = FailureRepository(conn)
    when = SEED_NOW
    reasons = [FailureReason.ENCRYPTED, FailureReason.ENCRYPTED, FailureReason.LOCKED]
    for number, reason in enumerate(reasons, start=1):
        failures.record(SEED_FOLDER / f"broken-{number}.pdf", reason, when)


def _add_runs(conn: IndexConnection) -> None:
    runs = RunRepository(conn)
    first_start = SEED_NOW - timedelta(days=1)
    first = runs.start(RunKind.MANUAL, first_start)
    runs.finish(first, RunSummary(kind=RunKind.MANUAL, started=first_start, finished=first_start))
    second = runs.start(RunKind.WATCH, SEED_NOW)
    runs.finish(
        second,
        RunSummary(
            kind=LAST_RUN_KIND,
            started=SEED_NOW,
            finished=SEED_NOW,
            new=LAST_RUN_NEW,
            failed=LAST_RUN_FAILED,
        ),
    )
