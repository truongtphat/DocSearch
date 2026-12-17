"""Re-queue of the OCR jobs that failed only because OCR was missing (M13-T17, D-097).

The index is a real temporary database. Jobs and failure rows are written with plain SQL so
that each test states the exact starting state it needs.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.index.migrate import open_migrated_index
from docsearch.index.requeue import UNAVAILABLE_ERROR, requeue_ocr_unavailable
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.search._index_seed import add_file, local_ns

WHEN = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
FAILED_ATTEMPTS = 3
PAGE_ERROR = "FakePageError"


def _open(tmp_path: Path) -> sqlite3.Connection:
    return open_migrated_index(tmp_path / "index.db")


def _add_scanned_file(conn: sqlite3.Connection, name: str) -> int:
    """A synthetic scanned file with no stored pages, in state ``failed``."""
    file_id = add_file(
        conn,
        Path(f"D:/Synthetic/requeue/{name}"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2026, 12, 1),
        pages=[],
    )
    conn.execute("UPDATE files SET state = ? WHERE id = ?", (str(FileState.FAILED), file_id))
    return file_id


def _add_job(conn: sqlite3.Connection, file_id: int, page: int, error: str | None) -> None:
    """A page that ran out of attempts: ``failed`` with ``error`` (None for no error code)."""
    conn.execute(
        "INSERT INTO ocr_jobs (file_id, page, priority, state, attempts, error, worker) "
        "VALUES (?, ?, 1, 'failed', ?, ?, 'w1')",
        (file_id, page, FAILED_ATTEMPTS, error),
    )


def _record_ocr_failure(conn: sqlite3.Connection, file_id: int, name: str) -> None:
    with UnitOfWork(conn) as uow:
        uow.failures.record(
            Path(f"D:/Synthetic/requeue/{name}"),
            FailureReason.OCR_FAILED,
            WHEN,
            detail="1 page(s) could not be read",
            file_id=file_id,
        )


def _job(conn: sqlite3.Connection, file_id: int, page: int) -> tuple[str, int, str | None]:
    row = conn.execute(
        "SELECT state, attempts, error FROM ocr_jobs WHERE file_id = ? AND page = ?",
        (file_id, page),
    ).fetchone()
    return str(row[0]), int(row[1]), None if row[2] is None else str(row[2])


def _state(conn: sqlite3.Connection, file_id: int) -> str:
    row = conn.execute("SELECT state FROM files WHERE id = ?", (file_id,)).fetchone()
    return str(row[0])


def _failure_rows(conn: sqlite3.Connection, file_id: int) -> int:
    row = conn.execute("SELECT COUNT(*) FROM failures WHERE file_id = ?", (file_id,)).fetchone()
    return int(row[0])


def test_unavailable_jobs_go_pending_with_attempts_reset(tmp_path: Path) -> None:
    conn = _open(tmp_path)
    try:
        file_id = _add_scanned_file(conn, "only-unavailable.pdf")
        _add_job(conn, file_id, 1, UNAVAILABLE_ERROR)
        _add_job(conn, file_id, 2, UNAVAILABLE_ERROR)

        queued = requeue_ocr_unavailable(conn)

        assert queued == 2
        assert _job(conn, file_id, 1) == ("pending", 0, None)
        assert _job(conn, file_id, 2) == ("pending", 0, None)
    finally:
        conn.close()


def test_file_with_only_unavailable_failures_loses_its_row_and_waits_for_ocr(
    tmp_path: Path,
) -> None:
    conn = _open(tmp_path)
    try:
        file_id = _add_scanned_file(conn, "only-unavailable.pdf")
        _add_job(conn, file_id, 1, UNAVAILABLE_ERROR)
        _record_ocr_failure(conn, file_id, "only-unavailable.pdf")

        requeue_ocr_unavailable(conn)

        assert _failure_rows(conn, file_id) == 0
        assert _state(conn, file_id) == str(FileState.OCR_PENDING)
    finally:
        conn.close()


def test_page_specific_failure_stays_failed_and_keeps_its_row(tmp_path: Path) -> None:
    conn = _open(tmp_path)
    try:
        file_id = _add_scanned_file(conn, "mixed.pdf")
        _add_job(conn, file_id, 1, UNAVAILABLE_ERROR)
        _add_job(conn, file_id, 2, PAGE_ERROR)
        _record_ocr_failure(conn, file_id, "mixed.pdf")

        queued = requeue_ocr_unavailable(conn)

        assert queued == 1
        assert _job(conn, file_id, 1) == ("pending", 0, None)
        assert _job(conn, file_id, 2) == ("failed", FAILED_ATTEMPTS, PAGE_ERROR)
        assert _failure_rows(conn, file_id) == 1
    finally:
        conn.close()


def test_file_with_only_page_specific_failures_is_left_alone(tmp_path: Path) -> None:
    conn = _open(tmp_path)
    try:
        file_id = _add_scanned_file(conn, "page-error.pdf")
        _add_job(conn, file_id, 1, PAGE_ERROR)
        _record_ocr_failure(conn, file_id, "page-error.pdf")

        queued = requeue_ocr_unavailable(conn)

        assert queued == 0
        assert _job(conn, file_id, 1) == ("failed", FAILED_ATTEMPTS, PAGE_ERROR)
        assert _failure_rows(conn, file_id) == 1
        assert _state(conn, file_id) == str(FileState.FAILED)
    finally:
        conn.close()


def test_failed_job_without_error_code_is_not_requeued(tmp_path: Path) -> None:
    conn = _open(tmp_path)
    try:
        file_id = _add_scanned_file(conn, "no-code.pdf")
        _add_job(conn, file_id, 1, None)

        queued = requeue_ocr_unavailable(conn)

        assert queued == 0
        assert _job(conn, file_id, 1) == ("failed", FAILED_ATTEMPTS, None)
    finally:
        conn.close()
