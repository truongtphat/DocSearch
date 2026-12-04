"""Problems, run history, current activity and retry of the status service (M5-T07).

Synthetic names only. The retry tests check that the original file keeps its bytes and its
modification time: retry changes the index, never the file.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import DaemonActivity, FailureReason, FileKind, FileState, RunKind
from docsearch.domain.models import FileRecord, RunSummary
from docsearch.index.bookkeeping import FailureRepository, RunRepository
from docsearch.index.control import ACTIVITY_KEY, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.services.status import StatusService
from tests.unit.services._status_seed import (
    LAST_RUN_KIND,
    OCR_PAGES,
    SEED_FOLDER,
    open_seeded,
)

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


@pytest.fixture
def index_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


def _service(path: Path) -> StatusService:
    return StatusService(connect=lambda: open_migrated_index(path), exists=lambda: True)


def _add_file(conn: IndexConnection, path: Path, state: FileState, size: int = 5) -> int:
    files = FileRepository(conn)
    root_id = files.ensure_root(path.parent)
    record = files.add(
        root_id,
        FileRecord(
            path=path,
            size=size,
            mtime_ns=1,
            kind=FileKind.PDF,
            state=state,
            hash="abc",
        ),
    )
    assert record.id is not None
    return record.id


def test_problems_are_read_one_page_at_a_time_in_record_order(index_path: Path) -> None:
    conn = open_migrated_index(index_path)
    try:
        failures = FailureRepository(conn)
        for number in range(5):
            failures.record(SEED_FOLDER / f"synthetic-{number}.pdf", FailureReason.LOCKED, NOW)
        conn.commit()
    finally:
        conn.close()
    service = _service(index_path)

    first = service.problems(limit=2, offset=0)
    last = service.problems(limit=2, offset=4)

    assert [problem.path.name for problem in first] == ["synthetic-0.pdf", "synthetic-1.pdf"]
    assert [problem.path.name for problem in last] == ["synthetic-4.pdf"]
    assert service.problem_count() == 5
    assert all(problem.reason is FailureReason.LOCKED for problem in first)


def test_a_problem_without_a_file_row_is_not_retryable(index_path: Path) -> None:
    conn = open_migrated_index(index_path)
    try:
        FailureRepository(conn).record(SEED_FOLDER / "synthetic-x.pdf", FailureReason.LOCKED, NOW)
        conn.commit()
    finally:
        conn.close()

    (problem,) = _service(index_path).problems(limit=10, offset=0)

    assert problem.file_id is None
    assert problem.retryable is False


def test_snapshot_reports_the_page_being_read_and_the_daemon_step(tmp_path: Path) -> None:
    folder = tmp_path / "seeded"
    folder.mkdir()
    open_seeded(folder).close()
    service = StatusService(
        connect=lambda: open_migrated_index(folder / "index.db"),
        exists=lambda: True,
    )
    conn = open_migrated_index(folder / "index.db")
    try:
        write_control(conn, ACTIVITY_KEY, DaemonActivity.SCANNING)
        conn.commit()
    finally:
        conn.close()

    report = service.snapshot()

    assert report.current is not None
    assert report.current.path == SEED_FOLDER / "synthetic-1.pdf"
    assert 1 <= report.current.page <= OCR_PAGES
    assert report.current.page_count is None
    assert report.step is DaemonActivity.SCANNING


def test_recent_runs_are_newest_first_and_limited(tmp_path: Path) -> None:
    folder = tmp_path / "seeded"
    folder.mkdir()
    open_seeded(folder).close()
    service = StatusService(
        connect=lambda: open_migrated_index(folder / "index.db"),
        exists=lambda: True,
    )

    runs = service.recent_runs(limit=1)

    assert len(runs) == 1
    assert runs[0].kind is LAST_RUN_KIND
    assert len(service.recent_runs(limit=20)) == 2


def test_retry_requeues_a_failed_file_and_never_touches_the_file(
    index_path: Path, tmp_path: Path
) -> None:
    original = tmp_path / "synthetic-broken.pdf"
    original.write_bytes(b"synthetic bytes")
    before = original.stat()
    conn = open_migrated_index(index_path)
    try:
        file_id = _add_file(conn, original, FileState.FAILED, size=before.st_size)
        FailureRepository(conn).record(original, FailureReason.CORRUPT, NOW, file_id=file_id)
        conn.commit()
    finally:
        conn.close()
    service = _service(index_path)

    service.retry(file_id)

    after = original.stat()
    assert original.read_bytes() == b"synthetic bytes"
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    assert service.problem_count() == 0
    conn = open_migrated_index(index_path)
    try:
        row = conn.execute("SELECT size, hash FROM files WHERE id = ?", (file_id,)).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert int(str(row[0])) == -1  # never equal to a real size, so pass 1 re-reads the file
    assert row[1] is None


def test_retry_of_an_ocr_failure_puts_the_failed_pages_back_in_the_queue(
    index_path: Path,
) -> None:
    conn = open_migrated_index(index_path)
    try:
        file_id = _add_file(conn, SEED_FOLDER / "synthetic-scan.pdf", FileState.FAILED)
        conn.execute(
            "INSERT INTO ocr_jobs (file_id, page, state, attempts, error) "
            "VALUES (?, 1, 'failed', 3, 'synthetic error')",
            (file_id,),
        )
        FailureRepository(conn).record(
            SEED_FOLDER / "synthetic-scan.pdf", FailureReason.OCR_FAILED, NOW, file_id=file_id
        )
        conn.commit()
    finally:
        conn.close()

    _service(index_path).retry(file_id)

    conn = open_migrated_index(index_path)
    try:
        job = conn.execute(
            "SELECT state, error FROM ocr_jobs WHERE file_id = ? AND page = 1", (file_id,)
        ).fetchone()
        state = conn.execute("SELECT state, size FROM files WHERE id = ?", (file_id,)).fetchone()
        failures = conn.execute("SELECT COUNT(*) FROM failures").fetchone()
    finally:
        conn.close()
    assert job is not None and state is not None and failures is not None
    assert (str(job[0]), job[1]) == ("pending", None)
    assert (str(state[0]), int(str(state[1]))) == (str(FileState.OCR_PENDING), 5)
    assert int(str(failures[0])) == 0


def test_retry_all_queues_every_failure_that_has_a_file_row(index_path: Path) -> None:
    conn = open_migrated_index(index_path)
    try:
        failures = FailureRepository(conn)
        for number in range(3):
            path = SEED_FOLDER / f"synthetic-{number}.pdf"
            file_id = _add_file(conn, path, FileState.FAILED)
            failures.record(path, FailureReason.ENCRYPTED, NOW, file_id=file_id)
        failures.record(SEED_FOLDER / "synthetic-loose.pdf", FailureReason.LOCKED, NOW)
        conn.commit()
    finally:
        conn.close()
    service = _service(index_path)

    queued = service.retry_all()

    assert queued == 3
    assert service.problem_count() == 1


def test_without_an_index_the_problem_and_retry_calls_do_nothing(tmp_path: Path) -> None:
    service = StatusService(
        connect=lambda: open_migrated_index(tmp_path / "never.db"),
        exists=lambda: False,
    )

    service.retry(1)

    assert service.problems(limit=10, offset=0) == ()
    assert service.problem_count() == 0
    assert service.retry_all() == 0
    assert service.recent_runs() == ()


def test_run_history_reads_back_every_counter(index_path: Path) -> None:
    conn = open_migrated_index(index_path)
    try:
        runs = RunRepository(conn)
        run_id = runs.start(RunKind.NIGHTLY, NOW)
        runs.finish(
            run_id,
            RunSummary(
                kind=RunKind.NIGHTLY, started=NOW, finished=NOW, new=1, changed=2, deleted=3
            ),
        )
        conn.commit()
    finally:
        conn.close()

    (run,) = _service(index_path).recent_runs(limit=5)

    assert (run.kind, run.new, run.changed, run.deleted) == (RunKind.NIGHTLY, 1, 2, 3)
