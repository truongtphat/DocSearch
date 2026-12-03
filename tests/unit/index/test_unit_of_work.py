"""Behaviour tests for UnitOfWork: commit, rollback on error, and no partial files."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.index.db import IndexDatabaseError
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.index.unit_of_work import TransactionError, UnitOfWork

ROOT = Path("D:/Synthetic/Docs")
NOW = datetime(2026, 3, 15, 8, 30, 0, tzinfo=UTC)


class SimulatedCrashError(RuntimeError):
    """Raised in the middle of a file to imitate a crash or an extractor failure."""


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(tmp_path / "index.db")
    try:
        yield db
    finally:
        db.close()


def _file(name: str) -> FileRecord:
    return FileRecord(path=ROOT / name, size=10, mtime_ns=20, kind=FileKind.PDF)


def _page(number: int, text: str) -> PageRecord:
    return PageRecord(number=number, text_original=text, text_search=text, source=TextSource.TEXT)


def _pages_then_crash(good: int) -> Iterator[PageRecord]:
    for number in range(1, good + 1):
        yield _page(number, f"trang {number}")
    raise SimulatedCrashError("extractor failed on page")


def _count(conn: sqlite3.Connection, sql: str) -> int:
    row = conn.execute(sql).fetchone()
    return int(row[0])


def _root_id(conn: sqlite3.Connection) -> int:
    return FileRepository(conn).ensure_root(ROOT)


def test_clean_exit_commits_file_and_pages(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with UnitOfWork(conn) as uow:
        stored = uow.files.add(root_id, _file("ok.pdf"))
        uow.pages.replace_pages(stored.id or 0, [_page(1, "hợp đồng"), _page(2, "trang hai")])
    assert conn.in_transaction is False
    assert _count(conn, "SELECT COUNT(*) FROM pages") == 2
    assert _count(conn, "SELECT COUNT(*) FROM files") == 1


def test_exception_rolls_back_file_row_and_partial_pages(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with pytest.raises(SimulatedCrashError), UnitOfWork(conn) as uow:
        stored = uow.files.add(root_id, _file("big.pdf"))
        uow.pages.replace_pages(stored.id or 0, _pages_then_crash(good=3))
    assert conn.in_transaction is False
    assert FileRepository(conn).get_by_path(ROOT / "big.pdf") is None
    assert _count(conn, "SELECT COUNT(*) FROM pages") == 0
    fts_hits = conn.execute(
        "SELECT COUNT(*) FROM pages_fts WHERE pages_fts MATCH 'trang'"
    ).fetchone()
    exact_hits = conn.execute(
        "SELECT COUNT(*) FROM pages_exact WHERE pages_exact MATCH 'trang'"
    ).fetchone()
    assert (int(fts_hits[0]), int(exact_hits[0])) == (0, 0)


def test_original_exception_is_re_raised_unchanged(conn: sqlite3.Connection) -> None:
    crash = SimulatedCrashError("boom")
    with pytest.raises(SimulatedCrashError) as raised, UnitOfWork(conn):
        raise crash
    assert raised.value is crash


def test_failed_reindex_keeps_previous_pages_searchable(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with UnitOfWork(conn) as uow:
        stored = uow.files.add(root_id, _file("revised.pdf"))
        uow.pages.replace_pages(stored.id or 0, [_page(1, "bản cũ"), _page(2, "bản cũ hai")])
    file_id = stored.id or 0
    with pytest.raises(SimulatedCrashError), UnitOfWork(conn) as uow:
        uow.pages.replace_pages(file_id, _pages_then_crash(good=1))
    assert _count(conn, f"SELECT COUNT(*) FROM pages WHERE file_id = {file_id}") == 2
    assert _count(conn, "SELECT COUNT(*) FROM pages_fts WHERE pages_fts MATCH 'cu'") == 2


def test_failure_recorded_after_rollback_is_kept(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with pytest.raises(SimulatedCrashError), UnitOfWork(conn) as uow:
        stored = uow.files.add(root_id, _file("bad.pdf"))
        uow.pages.replace_pages(stored.id or 0, _pages_then_crash(good=2))
    with UnitOfWork(conn) as uow:
        uow.failures.record(ROOT / "bad.pdf", FailureReason.CORRUPT, NOW)
    row = conn.execute(
        "SELECT reason FROM failures WHERE path = ?", (str(ROOT / "bad.pdf"),)
    ).fetchone()
    assert row[0] == "corrupt"
    assert FileRepository(conn).get_by_path(ROOT / "bad.pdf") is None


def test_nested_unit_of_work_is_refused_and_outer_still_commits(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with UnitOfWork(conn) as outer:
        outer.files.add(root_id, _file("outer.pdf"))
        with pytest.raises(TransactionError), UnitOfWork(conn):
            raise AssertionError("inner block must not run")
    assert conn.in_transaction is False
    assert FileRepository(conn).get_by_path(ROOT / "outer.pdf") is not None


def test_commit_failure_rolls_back_and_raises_index_error(conn: sqlite3.Connection) -> None:
    # A deferred foreign-key violation only fails at COMMIT, after the writes were made.
    with pytest.raises(IndexDatabaseError, match="rolled back") as raised, UnitOfWork(conn) as uow:
        conn.execute("PRAGMA defer_foreign_keys = ON")
        uow.files.add(999, _file("orphan.pdf"))
    assert isinstance(raised.value.__cause__, sqlite3.Error)
    assert conn.in_transaction is False
    assert FileRepository(conn).get_by_path(ROOT / "orphan.pdf") is None


def test_repositories_are_bound_to_the_transaction(conn: sqlite3.Connection) -> None:
    root_id = _root_id(conn)
    with UnitOfWork(conn) as uow:
        assert conn.in_transaction is True
        stored = uow.files.add(root_id, _file("state.pdf"))
        uow.files.update(
            FileRecord(
                path=stored.path,
                size=10,
                mtime_ns=21,
                kind=FileKind.PDF,
                state=FileState.COMPLETE,
                id=stored.id,
            ),
            indexed_at=NOW,
        )
    row = conn.execute("SELECT state, indexed_at FROM files").fetchone()
    assert (str(row[0]), str(row[1])) == ("complete", NOW.isoformat(timespec="microseconds"))
