"""Integration tests for the OCR worker pool: real spawned processes, a fake engine.

The engine comes from ``tests/integration/workers_support.py`` (no Tesseract needed). Every
test closes its pool and asserts that no child process is left alive.
"""

from __future__ import annotations

import multiprocessing
import sqlite3
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

import psutil
import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileRecord
from docsearch.index.db import connect
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.workers import OcrPageResult, OcrWorkerPool
from docsearch.ocr.base import OcrSettings

ENGINE_SOURCE = "tests.integration.workers_support:fake_engines"
PAUSE_LIMIT_SECONDS = 2.0
COLLECT_SECONDS = 60.0
SHORT_LEASE_SECONDS = 2
LONG_LEASE_SECONDS = 60


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    folder = tmp_path / "docs"
    folder.mkdir()
    return folder


@pytest.fixture
def pools() -> Iterator[list[OcrWorkerPool]]:
    created: list[OcrWorkerPool] = []
    yield created
    for pool in created:
        pool.stop(timeout=5.0)
        pool.close()
    assert multiprocessing.active_children() == []


def _start(
    created: list[OcrWorkerPool],
    db_path: Path,
    engine_name: str,
    *,
    workers: int = 2,
    max_pages: int = 200,
    page_timeout: float = 300.0,
    lease_seconds: int = LONG_LEASE_SECONDS,
    max_attempts: int = 3,
) -> OcrWorkerPool:
    pool = OcrWorkerPool(
        db_path,
        engine_name,
        OcrSettings(),
        workers=workers,
        max_pages=max_pages,
        page_timeout=page_timeout,
        lease_seconds=lease_seconds,
        max_attempts=max_attempts,
        engine_source=ENGINE_SOURCE,
    )
    created.append(pool)
    pool.start()
    return pool


def _enqueue(db_path: Path, docs: Path, files: Sequence[tuple[str, int]]) -> dict[str, int]:
    """Queue every page of each ``(name, page_count)`` file; return the file ids by name."""
    conn = open_migrated_index(db_path)
    try:
        repo = FileRepository(conn)
        root_id = repo.ensure_root(docs)
        queue = OcrJobQueue(conn, SystemClock())
        ids: dict[str, int] = {}
        for name, page_count in files:
            added = repo.add(
                root_id, FileRecord(path=docs / name, size=1, mtime_ns=2, kind=FileKind.PDF)
            )
            assert added.id is not None
            queue.enqueue(added.id, range(1, page_count + 1), priority=page_count)
            ids[name] = added.id
        return ids
    finally:
        conn.close()


def _collect(pool: OcrWorkerPool, expected: int, timeout: float) -> list[OcrPageResult]:
    """Poll the pool until ``expected`` results arrive or ``timeout`` seconds pass."""
    results: list[OcrPageResult] = []
    deadline = time.monotonic() + timeout
    while len(results) < expected and time.monotonic() < deadline:
        results.extend(pool.poll_results())
        time.sleep(0.05)
    return results


def _query_one(db_path: Path, sql: str, params: tuple[object, ...] = ()) -> tuple[object, ...]:
    conn = connect(db_path)
    try:
        row = conn.execute(sql, params).fetchone()
    finally:
        conn.close()
    assert row is not None
    return tuple(row)


def _job(db_path: Path, file_id: int, page: int = 1) -> tuple[object, ...]:
    return _query_one(
        db_path,
        "SELECT state, attempts, error FROM ocr_jobs WHERE file_id = ? AND page = ?",
        (file_id, page),
    )


def _query_count(conn: sqlite3.Connection, sql: str) -> int:
    row = conn.execute(sql).fetchone()
    return int(row[0])


def _attempts_total(conn: sqlite3.Connection) -> int:
    return _query_count(conn, "SELECT COALESCE(SUM(attempts), 0) FROM ocr_jobs")


def _keys(results: Sequence[OcrPageResult]) -> list[tuple[int, int]]:
    return sorted((result.file_id, result.page) for result in results)


def test_twenty_pages_are_each_done_exactly_once_by_two_workers(
    db_path: Path, docs: Path, pools: list[OcrWorkerPool]
) -> None:
    ids = _enqueue(db_path, docs, [("alpha.pdf", 10), ("beta.pdf", 10)])
    pool = _start(pools, db_path, "fake", workers=2)

    results = _collect(pool, 20, COLLECT_SECONDS)
    more = list(pool.poll_results())

    expected = sorted((ids[name], page) for name in ids for page in range(1, 11))
    assert _keys(results) == expected
    assert more == []
    assert all(
        _query_one(
            db_path,
            "SELECT state, attempts FROM ocr_jobs WHERE file_id = ? AND page = ?",
            (file_id, page),
        )
        == ("done", 1)
        for file_id, page in expected
    )
    progress = pool.progress()
    assert progress.done == 20
    assert progress.total_known == 20
    assert progress.eta_seconds == 0.0
    assert progress.workers_alive == 2


def test_pause_stops_claims_within_two_seconds_and_resume_finishes_the_rest(
    db_path: Path, docs: Path, pools: list[OcrWorkerPool]
) -> None:
    _enqueue(db_path, docs, [("slow-a.pdf", 10), ("slow-b.pdf", 10)])
    pool = _start(pools, db_path, "fake-slow", workers=2)
    early = _collect(pool, 3, COLLECT_SECONDS)

    pool.pause()
    paused_at = time.monotonic()
    conn = connect(db_path)
    try:
        last_change = paused_at
        last_total = _attempts_total(conn)
        while time.monotonic() - paused_at < 3.0:
            total = _attempts_total(conn)
            if total != last_total:
                last_total = total
                last_change = time.monotonic()
            time.sleep(0.05)
        pending = _query_count(conn, "SELECT COUNT(*) FROM ocr_jobs WHERE state = 'pending'")
    finally:
        conn.close()
    claim_delay = last_change - paused_at

    assert claim_delay <= PAUSE_LIMIT_SECONDS
    assert pending > 0
    progress = pool.progress()
    assert progress.total_known == 20
    assert progress.done >= len(early)
    assert progress.pages_per_minute > 0
    assert progress.eta_seconds is not None and progress.eta_seconds > 0

    pool.resume()
    rest = _collect(pool, 20 - len(early), COLLECT_SECONDS)
    everything = early + rest
    assert len(everything) == 20
    assert len(set(_keys(everything))) == 20
    assert pool.progress().done == 20


def test_killed_worker_mid_page_releases_its_job_to_another_worker(
    db_path: Path, docs: Path, pools: list[OcrWorkerPool]
) -> None:
    ids = _enqueue(db_path, docs, [("hang-once-a.pdf", 1)])
    pool = _start(pools, db_path, "fake-hang", workers=1, lease_seconds=SHORT_LEASE_SECONDS)
    marker = docs / "hang-once-a.pdf.seen"
    started = time.monotonic()
    while not marker.exists() and time.monotonic() - started < COLLECT_SECONDS:
        list(pool.poll_results())
        time.sleep(0.05)
    assert marker.exists()

    (victim,) = pool.worker_pids()
    psutil.Process(victim).kill()

    results = _collect(pool, 1, COLLECT_SECONDS)
    assert _keys(results) == [(ids["hang-once-a.pdf"], 1)]
    assert results[0].worker != "w0-1"
    assert _job(db_path, ids["hang-once-a.pdf"]) == ("done", 2, None)


def test_stuck_page_is_killed_at_the_timeout_and_failed_after_max_attempts(
    db_path: Path, docs: Path, pools: list[OcrWorkerPool]
) -> None:
    ids = _enqueue(db_path, docs, [("hang-always-a.pdf", 1)])
    pool = _start(
        pools,
        db_path,
        "fake-hang",
        workers=1,
        page_timeout=2.0,
        max_attempts=2,
        lease_seconds=LONG_LEASE_SECONDS,
    )
    file_id = ids["hang-always-a.pdf"]
    started = time.monotonic()
    state = ""
    while state != "failed" and time.monotonic() - started < COLLECT_SECONDS:
        assert list(pool.poll_results()) == []
        state = str(_job(db_path, file_id)[0])
        time.sleep(0.1)

    assert _job(db_path, file_id) == ("failed", 2, "timeout")
    assert pool.progress().workers_alive == 1


def test_worker_is_recycled_after_max_pages(
    db_path: Path, docs: Path, pools: list[OcrWorkerPool]
) -> None:
    _enqueue(db_path, docs, [("recycle-a.pdf", 6)])
    pool = _start(pools, db_path, "fake", workers=1, max_pages=2)

    results = _collect(pool, 6, COLLECT_SECONDS)

    assert len(results) == 6
    counts: dict[str, int] = {}
    for result in results:
        counts[result.worker] = counts.get(result.worker, 0) + 1
    assert max(counts.values()) <= 2
    assert len(counts) >= 3
