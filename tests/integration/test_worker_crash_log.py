"""A worker that dies at start is logged, and so is the pool giving up on it.

Before this, the pool replaced crashed workers silently and stopped after three crashes in a
row, so a packaged build whose workers could not start (missing ``freeze_support``) showed
only "no worker is alive" with no reason. Real worker processes, a fictional index.
"""

from __future__ import annotations

import logging
import multiprocessing
import time
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileRecord
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.workers import MAX_CRASHES_IN_ROW, OcrWorkerPool
from docsearch.ocr.base import OcrSettings

ENGINE_SOURCE = "tests.integration.workers_support:fake_engines"
UNKNOWN_ENGINE = "no-such-engine"  # the worker raises at start: exit code 1
WAIT_SECONDS = 60.0


def _queue_one_page(db_path: Path, docs: Path) -> None:
    conn = open_migrated_index(db_path)
    try:
        repo = FileRepository(conn)
        root_id = repo.ensure_root(docs)
        record = FileRecord(path=docs / "scan.pdf", size=1, mtime_ns=2, kind=FileKind.PDF)
        added = repo.add(root_id, record)
        assert added.id is not None
        OcrJobQueue(conn, SystemClock()).enqueue(added.id, [1], priority=1)
    finally:
        conn.close()


def test_crashing_worker_is_logged_and_the_pool_says_when_it_gives_up(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    db_path = tmp_path / "index.db"
    docs = tmp_path / "docs"
    docs.mkdir()
    open_migrated_index(db_path).close()
    _queue_one_page(db_path, docs)
    pool = OcrWorkerPool(
        db_path, UNKNOWN_ENGINE, OcrSettings(), workers=1, engine_source=ENGINE_SOURCE
    )
    caplog.set_level(logging.WARNING, logger="docsearch.ocr")
    pool.start()
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < deadline:
            list(pool.poll_results())
            if pool.progress().workers_alive == 0:
                break
            time.sleep(0.1)
        assert pool.progress().workers_alive == 0
    finally:
        pool.close()
    assert multiprocessing.active_children() == []
    messages = [record.getMessage() for record in caplog.records]
    exits = [m for m in messages if m.startswith("OCR worker 0 exited with code")]
    assert len(exits) == MAX_CRASHES_IN_ROW
    assert f"OCR worker 0 not restarted: it crashed {MAX_CRASHES_IN_ROW} times in a row" in messages
