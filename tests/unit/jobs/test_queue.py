"""Behaviour tests for the OCR job queue, using a fake clock and real SQLite files."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileRecord, JobCounts, OcrJob
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import LeaseLostError, OcrJobQueue

ROOT = Path("D:/Synthetic/Docs")
START = datetime(2026, 4, 1, 9, 0, 0, tzinfo=UTC)
LEASE = 60


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self, start: datetime) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    conn = open_migrated_index(path)
    conn.close()
    return path


@pytest.fixture
def conn(db_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(db_path)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(START)


@pytest.fixture
def queue(conn: sqlite3.Connection, clock: FakeClock) -> OcrJobQueue:
    return OcrJobQueue(conn, clock, lease_seconds=LEASE, max_attempts=3)


def _add_file(conn: sqlite3.Connection, name: str) -> int:
    root_id = FileRepository(conn).ensure_root(ROOT)
    added = FileRepository(conn).add(
        root_id, FileRecord(path=ROOT / name, size=1, mtime_ns=2, kind=FileKind.PDF)
    )
    assert added.id is not None
    return added.id


def _single_value(conn: sqlite3.Connection, sql: str, params: tuple[object, ...] = ()) -> str:
    row = conn.execute(sql, params).fetchone()
    assert row is not None
    return str(row[0])


def test_claim_order_is_priority_then_page(conn: sqlite3.Connection, queue: OcrJobQueue) -> None:
    small = _add_file(conn, "small.pdf")
    large = _add_file(conn, "large.pdf")
    queue.enqueue(large, [1, 2, 3], priority=3)
    queue.enqueue(small, [1], priority=1)

    claimed = [queue.claim("w1") for _ in range(4)]

    assert [(job.file_id, job.page) for job in claimed if job is not None] == [
        (small, 1),
        (large, 1),
        (large, 2),
        (large, 3),
    ]


def test_claim_on_empty_queue_returns_none(queue: OcrJobQueue) -> None:
    assert queue.claim("w1") is None


def test_claimed_job_carries_attempts_and_priority(
    conn: sqlite3.Connection, queue: OcrJobQueue
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [4], priority=7)

    job = queue.claim("w1")

    assert job == OcrJob(file_id=file_id, page=4, attempts=1, priority=7)


def test_two_connections_never_claim_the_same_job(db_path: Path, clock: FakeClock) -> None:
    first_conn = open_migrated_index(db_path)
    second_conn = open_migrated_index(db_path)
    try:
        file_id = _add_file(first_conn, "shared.pdf")
        OcrJobQueue(first_conn, clock).enqueue(file_id, [1, 2, 3], priority=3)
        first = OcrJobQueue(first_conn, clock)
        second = OcrJobQueue(second_conn, clock)

        claims = [first.claim("w1"), second.claim("w2"), first.claim("w1"), second.claim("w2")]

        pages = [job.page for job in claims if job is not None]
        assert sorted(pages) == [1, 2, 3]
        assert claims[3] is None
    finally:
        first_conn.close()
        second_conn.close()


def test_complete_marks_job_done(conn: sqlite3.Connection, queue: OcrJobQueue) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    job = queue.claim("w1")
    assert job is not None

    queue.complete(job)

    assert queue.counts() == JobCounts(pending=0, running=0, done=1, failed=0)
    assert queue.remaining(file_id) == 0


def test_completing_a_job_twice_raises_lease_lost(
    conn: sqlite3.Connection, queue: OcrJobQueue
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    job = queue.claim("w1")
    assert job is not None
    queue.complete(job)

    with pytest.raises(LeaseLostError):
        queue.complete(job)


def test_fail_returns_job_to_pending_until_max_attempts(
    conn: sqlite3.Connection, queue: OcrJobQueue
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)

    first = queue.claim("w1")
    assert first is not None
    assert queue.fail(first, "TimeoutError") is False
    assert queue.counts().pending == 1

    second = queue.claim("w1")
    assert second is not None and second.attempts == 2
    assert queue.fail(second, "TimeoutError") is False

    third = queue.claim("w1")
    assert third is not None and third.attempts == 3
    assert queue.fail(third, "TimeoutError") is True

    assert queue.counts() == JobCounts(pending=0, running=0, done=0, failed=1)
    assert queue.claim("w1") is None


def test_fail_stores_the_error_code(conn: sqlite3.Connection, queue: OcrJobQueue) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    job = queue.claim("w1")
    assert job is not None

    queue.fail(job, "TimeoutError")

    assert _single_value(conn, "SELECT error FROM ocr_jobs WHERE file_id = ?", (file_id,)) == (
        "TimeoutError"
    )


def test_lease_expiry_returns_job_to_pending_and_claim_gets_it(
    conn: sqlite3.Connection, queue: OcrJobQueue, clock: FakeClock
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    first = queue.claim("w1")
    assert first is not None

    clock.advance(LEASE + 1)

    assert queue.recover_expired() == 1
    assert queue.counts().pending == 1
    again = queue.claim("w2")
    assert again is not None
    assert (again.file_id, again.page, again.attempts) == (file_id, 1, 2)


def test_claim_recovers_an_expired_lease_by_itself(
    conn: sqlite3.Connection, queue: OcrJobQueue, clock: FakeClock
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    assert queue.claim("w1") is not None

    clock.advance(LEASE + 1)

    job = queue.claim("w2")
    assert job is not None and job.attempts == 2


def test_heartbeat_extends_the_lease(
    conn: sqlite3.Connection, queue: OcrJobQueue, clock: FakeClock
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    job = queue.claim("w1")
    assert job is not None

    clock.advance(LEASE - 10)
    queue.heartbeat(job)
    clock.advance(LEASE - 10)

    assert queue.recover_expired() == 0
    assert queue.counts().running == 1


def test_expired_worker_cannot_complete_a_re_claimed_job(
    conn: sqlite3.Connection, queue: OcrJobQueue, clock: FakeClock
) -> None:
    file_id = _add_file(conn, "a.pdf")
    queue.enqueue(file_id, [1], priority=1)
    stale = queue.claim("w1")
    assert stale is not None

    clock.advance(LEASE + 1)
    fresh = queue.claim("w2")
    assert fresh is not None

    with pytest.raises(LeaseLostError):
        queue.complete(stale)
    with pytest.raises(LeaseLostError):
        queue.heartbeat(stale)
    queue.complete(fresh)
    assert queue.counts().done == 1


def test_resume_after_simulated_crash(db_path: Path, clock: FakeClock) -> None:
    crashed_conn = open_migrated_index(db_path)
    file_id = _add_file(crashed_conn, "crash.pdf")
    OcrJobQueue(crashed_conn, clock, lease_seconds=LEASE).enqueue(file_id, [1, 2], priority=2)
    claimed = OcrJobQueue(crashed_conn, clock, lease_seconds=LEASE).claim("worker-before-crash")
    assert claimed is not None and claimed.attempts == 1
    # Simulated crash: the process dies without completing or failing the job.
    crashed_conn.close()

    clock.advance(LEASE + 1)
    resumed_conn = open_migrated_index(db_path)
    try:
        resumed = OcrJobQueue(resumed_conn, clock, lease_seconds=LEASE)
        assert resumed.recover_expired() == 1
        assert resumed.counts() == JobCounts(pending=2, running=0, done=0, failed=0)

        again = resumed.claim("worker-after-restart")
        assert again is not None
        assert (again.file_id, again.page) == (claimed.file_id, 1)
        assert again.attempts == 2
        assert resumed.remaining(file_id) == 2
    finally:
        resumed_conn.close()


def test_cancel_file_drops_pending_and_running_jobs_only(
    conn: sqlite3.Connection, queue: OcrJobQueue
) -> None:
    changed = _add_file(conn, "changed.pdf")
    other = _add_file(conn, "other.pdf")
    queue.enqueue(changed, [1, 2, 3], priority=3)
    queue.enqueue(other, [1], priority=1)
    running = queue.claim("w1")
    assert running is not None and running.file_id == other

    assert queue.cancel_file(changed) == 3
    assert queue.remaining(changed) == 0
    assert queue.remaining(other) == 1
    assert queue.counts() == JobCounts(pending=0, running=1, done=0, failed=0)


def test_enqueue_is_idempotent(conn: sqlite3.Connection, queue: OcrJobQueue) -> None:
    file_id = _add_file(conn, "a.pdf")

    assert queue.enqueue(file_id, [1, 2], priority=2) == 2
    assert queue.enqueue(file_id, [1, 2, 3], priority=2) == 1
    assert queue.remaining(file_id) == 3


def test_enqueue_rejects_page_numbers_below_one(
    conn: sqlite3.Connection, queue: OcrJobQueue
) -> None:
    file_id = _add_file(conn, "a.pdf")

    with pytest.raises(ValueError, match="start at 1"):
        queue.enqueue(file_id, [0], priority=1)


def test_deleting_a_file_removes_its_jobs(conn: sqlite3.Connection, queue: OcrJobQueue) -> None:
    file_id = _add_file(conn, "gone.pdf")
    queue.enqueue(file_id, [1, 2], priority=2)

    FileRepository(conn).delete(file_id)

    assert queue.counts() == JobCounts(pending=0, running=0, done=0, failed=0)


def test_constructor_rejects_nonsense_policy(conn: sqlite3.Connection, clock: FakeClock) -> None:
    with pytest.raises(ValueError, match="lease_seconds"):
        OcrJobQueue(conn, clock, lease_seconds=0)
    with pytest.raises(ValueError, match="max_attempts"):
        OcrJobQueue(conn, clock, max_attempts=0)
