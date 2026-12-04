# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""A pause survives an ``index`` run (M3-T11): no worker starts while OCR is paused.

Pass 2 leaves the jobs pending and the file ``ocr_pending``; ``resume`` lets the next run OCR
them. The pool's ``start`` keeps a stored pause too. Real SQLite index and queue, fake engine.
"""

from __future__ import annotations

import multiprocessing
import time
from pathlib import Path

import pytest

from docsearch.domain.enums import FileState, RunKind
from docsearch.domain.models import JobCounts
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.base import OcrSettings
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, FakeEngine, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    fake_pool,
    index_once,
    ocr_pass_for,
    queue_counts_of,
    record_of,
    service_for,
    settings_for,
)

ENGINE_SOURCE = "tests.integration.workers_support:fake_engines"
PAGES = 2
POOL_WAIT_SECONDS = 1.0


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(T0)


def _set_state(db: Path, state: OcrRunState) -> None:
    conn = open_migrated_index(db)
    try:
        OcrControl(conn).set_state(state)
    finally:
        conn.close()


def _state(db: Path) -> OcrRunState:
    conn = open_migrated_index(db)
    try:
        return OcrControl(conn).get_state()
    finally:
        conn.close()


def _scanned_index(root: Path, db: Path) -> None:
    """Index one scanned document (pass 1 only): its file waits in ``ocr_pending``."""
    write_layout_pdf(root / DOC, [None] * PAGES)
    index_once(db, settings_for(root))


def test_index_while_paused_starts_no_worker_and_keeps_the_jobs(
    root: Path, db: Path, clock: FakeClock
) -> None:
    _scanned_index(root, db)
    _set_state(db, OcrRunState.PAUSED)
    engine = FakeEngine()
    settings = settings_for(root)
    ocr = ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock))

    service_for(db, settings, ocr).run(RunKind.MANUAL)

    assert engine.calls == []
    assert queue_counts_of(db, clock) == JobCounts(pending=PAGES, running=0, done=0, failed=0)
    assert record_of(db, root / DOC).state is FileState.OCR_PENDING
    assert _state(db) is OcrRunState.PAUSED


def test_resume_then_index_ocrs_the_waiting_pages(root: Path, db: Path, clock: FakeClock) -> None:
    _scanned_index(root, db)
    _set_state(db, OcrRunState.PAUSED)
    settings = settings_for(root)
    paused_engine = FakeEngine()
    service_for(
        db, settings, ocr_pass_for(db, settings, clock, fake_pool(db, paused_engine, clock))
    ).run(RunKind.MANUAL)
    _set_state(db, OcrRunState.RUN)
    engine = FakeEngine()

    service_for(db, settings, ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock))).run(
        RunKind.MANUAL
    )

    assert len(engine.calls) == PAGES
    assert queue_counts_of(db, clock) == JobCounts(pending=0, running=0, done=PAGES, failed=0)
    assert record_of(db, root / DOC).state is FileState.COMPLETE


def test_starting_the_pool_keeps_a_stored_pause(root: Path, db: Path) -> None:
    _scanned_index(root, db)
    _enqueue_pages(db, root)
    _set_state(db, OcrRunState.PAUSED)
    pool = _pool(db)
    try:
        pool.start()
        time.sleep(POOL_WAIT_SECONDS)

        assert _state(db) is OcrRunState.PAUSED
        assert _done_jobs(db) == 0
    finally:
        pool.stop(timeout=5.0)
        pool.close()
    assert multiprocessing.active_children() == []


def test_starting_the_pool_after_a_stop_runs_again(root: Path, db: Path) -> None:
    _scanned_index(root, db)
    _set_state(db, OcrRunState.STOPPED)
    pool = _pool(db)
    try:
        pool.start()
        assert _state(db) is OcrRunState.RUN
    finally:
        pool.stop(timeout=5.0)
        pool.close()
    assert multiprocessing.active_children() == []


def _pool(db: Path) -> OcrWorkerPool:
    return OcrWorkerPool(db, "fake-slow", OcrSettings(), workers=1, engine_source=ENGINE_SOURCE)


def _enqueue_pages(db: Path, root: Path) -> None:
    conn = open_migrated_index(db)
    try:
        file_id = record_of(db, root / DOC).id
        assert file_id is not None
        OcrJobQueue(conn, SystemClock()).enqueue(file_id, range(1, PAGES + 1), priority=PAGES)
    finally:
        conn.close()


def _done_jobs(db: Path) -> int:
    return queue_counts_of(db, SystemClock()).done
