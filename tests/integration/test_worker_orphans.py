"""OCR workers do not outlive the process that started them, even when that one is killed.

A child process stands in for the background indexer: it starts a real pool with the fake engine
and is then ended with no chance to clean up, as the app does when a stop takes too long.
"""

from __future__ import annotations

import multiprocessing
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import psutil
import pytest

from docsearch.index.db import connect
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.parent_watch import EXIT_GRACE_SECONDS
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.base import OcrSettings
from tests.integration.test_workers import _collect, _enqueue, _job

ENGINE_SOURCE = "tests.integration.workers_support:fake_engines"
START_SECONDS = 30.0
# Workers run below normal priority, so other programs come first: on a free PC they end in 0.3 s,
# in a busy moment up to 33 s (measured, M15-T37). This limit only ends a hopeless wait.
STOP_SECONDS = 60.0
# After the indexer's end two workers may finish their page and take one more before they notice.
# One that does not notice goes on until the forced end, about 40 pages.
PAGES_IN_HAND = 8
SHORT_LEASE_SECONDS = 2


def _pool(db_path: Path, engine_name: str, workers: int) -> OcrWorkerPool:
    return OcrWorkerPool(
        db_path,
        engine_name,
        OcrSettings(),
        workers=workers,
        lease_seconds=SHORT_LEASE_SECONDS,
        engine_source=ENGINE_SOURCE,
    )


def _indexer(db_path: Path, engine_name: str) -> None:
    """The stand-in indexer: starts the workers and then only waits to be killed."""
    _pool(db_path, engine_name, workers=2).start()
    time.sleep(120)


def _wait(condition: Callable[[], bool], seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def _claimed(db_path: Path) -> int:
    conn = connect(db_path)
    try:
        return int(conn.execute("SELECT count(*) FROM ocr_jobs WHERE attempts > 0").fetchone()[0])
    finally:
        conn.close()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


@pytest.fixture
def kill_indexer(db_path: Path) -> Iterator[Callable[[str, int], list[psutil.Process]]]:
    """Start the indexer, wait until ``pages`` are claimed, kill it; return its workers."""
    seen: list[psutil.Process] = []

    def run(engine_name: str, pages: int) -> list[psutil.Process]:
        indexer = multiprocessing.get_context("spawn").Process(
            target=_indexer, args=(db_path, engine_name)
        )
        indexer.start()
        parent = psutil.Process(indexer.pid)
        try:
            assert _wait(lambda: len(parent.children()) == 2, START_SECONDS)
            seen.extend(parent.children())
            assert _wait(lambda: _claimed(db_path) >= pages, START_SECONDS)
            if pages == 0:  # idle workers: let them get past their start
                time.sleep(2.0)
            assert all(worker.is_running() for worker in seen)
        finally:
            indexer.kill()
            indexer.join()
        return seen

    yield run
    for worker in seen:
        if worker.is_running():
            worker.kill()


def _gone(workers: list[psutil.Process], seconds: float) -> bool:
    return not psutil.wait_procs(workers, timeout=seconds)[1]


def test_idle_workers_exit_when_the_indexer_is_killed(
    kill_indexer: Callable[[str, int], list[psutil.Process]],
) -> None:
    assert _gone(kill_indexer("fake", 0), STOP_SECONDS)


def test_busy_workers_take_no_more_pages_when_the_indexer_is_killed(
    kill_indexer: Callable[[str, int], list[psutil.Process]], db_path: Path, tmp_path: Path
) -> None:
    _enqueue(db_path, tmp_path, [("many.pdf", 400)])
    workers = kill_indexer("fake-slow", 2)
    claimed = _claimed(db_path)
    assert _gone(workers, STOP_SECONDS)
    assert _claimed(db_path) <= claimed + PAGES_IN_HAND


def test_a_worker_stuck_in_a_page_exits_and_the_page_is_read_later(
    kill_indexer: Callable[[str, int], list[psutil.Process]], db_path: Path, tmp_path: Path
) -> None:
    file_id = _enqueue(db_path, tmp_path, [("hang-once.pdf", 1)])["hang-once.pdf"]
    assert _gone(kill_indexer("fake-hang", 1), EXIT_GRACE_SECONDS + STOP_SECONDS)
    pool = _pool(db_path, "fake-hang", workers=1)
    pool.start()
    try:
        results = _collect(pool, 1, START_SECONDS)
        assert [(result.file_id, result.page) for result in results] == [(file_id, 1)]
        assert _wait(lambda: _job(db_path, file_id)[0] == "done", START_SECONDS)
    finally:
        pool.stop(timeout=STOP_SECONDS)
        pool.close()
