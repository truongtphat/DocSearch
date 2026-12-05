"""Status queries: files per kind (failed left out) and stored pages (M8-T02). Synthetic."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, FileState
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository
from docsearch.index.status_queries import files_by_kind, stored_pages
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    add_file(
        connection,
        Path("D:\\Tai lieu\\hop_dong_a.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 1, 1),
        pages=[make_page(1, "hop dong"), make_page(2, "phu luc")],
    )
    add_file(
        connection,
        Path("D:\\Tai lieu\\hop_dong_b.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 1, 2),
        pages=[make_page(1, "bien ban")],
    )
    add_file(
        connection,
        Path("D:\\Tai lieu\\ghi_chu.docx"),
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2024, 1, 3),
        pages=[make_page(1, "ghi chu"), make_page(2, "bang tinh")],
    )
    failed_id = add_file(
        connection,
        Path("D:\\Tai lieu\\hong.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 1, 4),
        pages=[],
    )
    _mark_failed(connection, failed_id)
    yield connection
    connection.close()


def _mark_failed(conn: IndexConnection, file_id: int) -> None:
    files = FileRepository(conn)
    record = files.get_by_id(file_id)
    assert record is not None
    with UnitOfWork(conn):
        files.update(replace(record, state=FileState.FAILED))


def test_files_by_kind_counts_non_failed_files_per_kind(conn: IndexConnection) -> None:
    assert dict(files_by_kind(conn)) == {FileKind.PDF: 2, FileKind.DOCX: 1}


def test_failed_files_are_not_counted_in_any_kind(conn: IndexConnection) -> None:
    assert sum(files_by_kind(conn).values()) == 3


def test_stored_pages_counts_rows_of_all_files(conn: IndexConnection) -> None:
    assert stored_pages(conn) == 5


def test_unknown_kind_string_maps_to_unknown(conn: IndexConnection) -> None:
    with UnitOfWork(conn):
        conn.execute("UPDATE files SET kind = 'weird' WHERE path LIKE '%ghi_chu.docx'")

    counts = files_by_kind(conn)

    assert dict(counts) == {FileKind.PDF: 2, FileKind.UNKNOWN: 1}


def test_empty_index_has_no_kinds_and_no_pages(tmp_path: Path) -> None:
    empty = open_index(tmp_path)
    try:
        assert dict(files_by_kind(empty)) == {}
        assert stored_pages(empty) == 0
    finally:
        empty.close()
