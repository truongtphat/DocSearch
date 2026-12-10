"""Two indexers meet on one file: the second writer updates the row, never stops (M10-T08).

On a second PC ``docsearch-cli index`` stopped with "file cannot be added (duplicate path or
unknown root)": the app's background indexer saved the same new file between the CLI's change
detection and its write. These tests put a row in place at exactly that moment.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.scanning.changes import Observed
from docsearch.services.indexing_pages import ExtractionProgress
from docsearch.services.indexing_writes import FileTarget, IndexWriter

NOW = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
ROOT = Path("D:/HD")
FILE = ROOT / "Vung A" / "Ho so" / "Thu xac nhan.pdf"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_migrated_index(tmp_path / "index.db")
    yield connection
    connection.close()


def _observed(path: Path = FILE) -> Observed:
    return Observed(path=path, size=100, mtime_ns=5, hash="h1")


def _saved_by_the_other_indexer(conn: IndexConnection, root_id: int, path: Path) -> FileRecord:
    files = FileRepository(conn)
    record = files.add(root_id, FileRecord(path=path, size=100, mtime_ns=5, kind=FileKind.PDF))
    conn.commit()
    return record


def _page() -> PageRecord:
    return PageRecord(
        number=1, text_original="Hop dong", text_search="hop dong", source=TextSource.TEXT
    )


def _rows(conn: IndexConnection) -> list[tuple[object, ...]]:
    return [tuple(row) for row in conn.execute("SELECT path, state, page_count FROM files")]


def test_new_file_already_saved_by_another_indexer_is_updated_not_duplicated(
    conn: IndexConnection,
) -> None:
    writer = IndexWriter(conn, lambda: NOW)
    root_id = writer.ensure_root(ROOT)
    target = FileTarget(root_id=root_id, observed=_observed(), record=None, kind=FileKind.PDF)
    _saved_by_the_other_indexer(conn, root_id, FILE)  # between detection and write

    writer.write_content(target, iter([_page()]), ExtractionProgress(units=1))

    assert _rows(conn) == [(str(FILE), FileState.COMPLETE.value, 1)]


def test_failure_of_a_file_saved_by_another_indexer_is_recorded_on_its_row(
    conn: IndexConnection,
) -> None:
    writer = IndexWriter(conn, lambda: NOW)
    root_id = writer.ensure_root(ROOT)
    target = FileTarget(root_id=root_id, observed=_observed(), record=None, kind=FileKind.PDF)
    _saved_by_the_other_indexer(conn, root_id, FILE)

    writer.write_failure(target, FailureReason.CORRUPT, "damaged")

    assert _rows(conn) == [(str(FILE), FileState.FAILED.value, 0)]


def test_move_already_recorded_by_another_indexer_only_drops_the_old_row(
    conn: IndexConnection,
) -> None:
    writer = IndexWriter(conn, lambda: NOW)
    root_id = writer.ensure_root(ROOT)
    old = _saved_by_the_other_indexer(conn, root_id, ROOT / "old" / "a.pdf")
    new_path = ROOT / "new" / "a.pdf"
    _saved_by_the_other_indexer(conn, root_id, new_path)  # the other indexer saw the move

    writer.write_moved(root_id, _observed(new_path), FileKind.PDF, old=old, removed=None)

    assert [row[0] for row in _rows(conn)] == [str(new_path)]
