"""A small synthetic index with failed files, for the ``retry`` tests (M13-T18).

Three failed files have an index row (retryable); one failed path has no row (not retryable).
Every name is invented and every file is placed in the folder the test passes in.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.models import FileRecord
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository

RETRYABLE_COUNT = 3
LOOSE_NAME = "synthetic-loose.pdf"
SEED_TIME = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def retryable_path(folder: Path, number: int) -> Path:
    """The path of the failed file with an index row, number ``number`` (1-based)."""
    return folder / f"synthetic-{number}.pdf"


def loose_path(folder: Path) -> Path:
    """The path of the failed file that has no index row."""
    return folder / LOOSE_NAME


def seed_failures(index_path: Path, folder: Path) -> None:
    """Create the index at ``index_path`` with the failed files of ``folder``."""
    conn = open_migrated_index(index_path)
    try:
        _add_retryable(conn, folder)
        FailureRepository(conn).record(loose_path(folder), FailureReason.LOCKED, SEED_TIME)
        conn.commit()
    finally:
        conn.close()


def _add_retryable(conn: IndexConnection, folder: Path) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(folder)
    failures = FailureRepository(conn)
    for number in range(1, RETRYABLE_COUNT + 1):
        path = retryable_path(folder, number)
        record = files.add(
            root_id,
            FileRecord(
                path=path,
                size=5,
                mtime_ns=1,
                kind=FileKind.PDF,
                state=FileState.FAILED,
                hash="abc",
            ),
        )
        assert record.id is not None
        failures.record(path, FailureReason.ENCRYPTED, SEED_TIME, file_id=record.id)


def failure_rows(index_path: Path) -> list[tuple[str, str]]:
    """``(path, reason)`` of every failure row, in record order."""
    conn = open_migrated_index(index_path)
    try:
        rows = conn.execute("SELECT path, reason FROM failures ORDER BY id").fetchall()
    finally:
        conn.close()
    return [(str(row[0]), str(row[1])) for row in rows]


def file_rows(index_path: Path) -> list[tuple[str, str, int, str | None]]:
    """``(path, state, size, hash)`` of every file row, in id order."""
    conn = open_migrated_index(index_path)
    try:
        rows = conn.execute("SELECT path, state, size, hash FROM files ORDER BY id").fetchall()
    finally:
        conn.close()
    return [(str(row[0]), str(row[1]), int(str(row[2])), _text_or_none(row[3])) for row in rows]


def _text_or_none(value: object) -> str | None:
    return None if value is None else str(value)
