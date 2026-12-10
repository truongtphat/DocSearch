"""Browse SQL: files listed with no words, by date, folder and type (M11-T03)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.models import MatchScope
from docsearch.index.browse_queries import SqlBrowseStore, browse_sql
from docsearch.index.db import IndexConnection
from docsearch.index.scope_sql import scope_sql
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

F_OLD = Path("D:\\Demo\\HopDong\\a.pdf")
F_NEW = Path("D:\\Demo\\HopDong\\b.docx")
F_OTHER = Path("D:\\Demo\\Khac\\c.pdf")
F_SIBLING = Path("D:\\Demo\\HopDong2\\d.pdf")

YEAR_2024 = (local_ns(2024, 1, 1, 0, 0), local_ns(2025, 1, 1, 0, 0))


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    yield connection
    connection.close()


def _scope(
    *,
    folder: str | None = None,
    kinds: tuple[str, ...] = (),
    dates: tuple[int, int] | None = None,
) -> MatchScope:
    start, end = dates if dates is not None else (None, None)
    return MatchScope(folder=folder, kinds=kinds, modified_from_ns=start, modified_to_ns=end)


def _ids(store: SqlBrowseStore, scope: MatchScope, *, newest_first: bool = True) -> list[int]:
    rows = store.fetch_browse(scope, newest_first=newest_first, limit=100, offset=0)
    return [row.file_id for row in rows]


def _plan_detail(conn: IndexConnection, sql: str, params: tuple[object, ...]) -> str:
    rows = conn.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
    return " ".join(str(row[3]) for row in rows)


def test_browse_lists_only_files_with_pages(conn: IndexConnection) -> None:
    with_pages = add_file(
        conn,
        F_OLD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "hop dong")],
    )
    add_file(conn, F_NEW, kind=FileKind.DOCX, mtime_ns=local_ns(2024, 3, 3), pages=[])
    store = SqlBrowseStore(conn)

    assert store.count_browse(_scope()) == 1
    assert _ids(store, _scope()) == [with_pages]


def test_browse_newest_and_oldest_order_with_ties(conn: IndexConnection) -> None:
    tie_first = add_file(
        conn,
        F_OLD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 5, 5),
        pages=[make_page(1, "mot")],
    )
    tie_second = add_file(
        conn,
        F_NEW,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 5, 5),
        pages=[make_page(1, "hai")],
    )
    oldest = add_file(
        conn,
        F_OTHER,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2023, 1, 1),
        pages=[make_page(1, "ba")],
    )
    store = SqlBrowseStore(conn)

    assert _ids(store, _scope(), newest_first=True) == [tie_second, tie_first, oldest]
    assert _ids(store, _scope(), newest_first=False) == [oldest, tie_first, tie_second]


def test_browse_scope_date_folder_kind(conn: IndexConnection) -> None:
    old = add_file(
        conn,
        F_OLD,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "a")],
    )
    new = add_file(
        conn,
        F_NEW,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2024, 3, 3),
        pages=[make_page(1, "b")],
    )
    other = add_file(
        conn,
        F_OTHER,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2023, 5, 5),
        pages=[make_page(1, "c")],
    )
    sibling = add_file(
        conn,
        F_SIBLING,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 4, 4),
        pages=[make_page(1, "d")],
    )
    store = SqlBrowseStore(conn)

    by_date = _scope(dates=YEAR_2024)
    assert _ids(store, by_date) == [sibling, new, old]
    assert store.count_browse(by_date) == 3

    by_folder = _scope(folder="D:\\Demo\\HopDong")
    assert _ids(store, by_folder) == [new, old]
    assert store.count_browse(by_folder) == 2
    assert other not in _ids(store, by_folder)
    assert sibling not in _ids(store, by_folder)

    by_type_and_date = _scope(kinds=("pdf",), dates=YEAR_2024)
    assert _ids(store, by_type_and_date) == [sibling, old]
    assert store.count_browse(by_type_and_date) == 2
    assert new not in _ids(store, by_type_and_date)


def test_browse_paging_is_stable(conn: IndexConnection) -> None:
    ids = [
        add_file(
            conn,
            Path(f"D:\\Demo\\Lo\\{number:02d}.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 6, 6),
            pages=[make_page(1, f"so {number}")],
        )
        for number in range(25)
    ]
    store = SqlBrowseStore(conn)

    assert store.count_browse(_scope()) == 25
    pages = [
        [
            row.file_id
            for row in store.fetch_browse(_scope(), newest_first=True, limit=10, offset=offset)
        ]
        for offset in (0, 10, 20)
    ]
    assert [len(page) for page in pages] == [10, 10, 5]
    assert sorted(file_id for page in pages for file_id in page) == sorted(ids)


def test_browse_query_uses_mtime_index(conn: IndexConnection) -> None:
    date_scope = _scope(dates=YEAR_2024)
    date_clause, date_params = scope_sql(date_scope)
    date_plan = _plan_detail(conn, browse_sql(date_clause, True), (*date_params, 10, 0))
    empty_clause, empty_params = scope_sql(_scope())
    empty_plan = _plan_detail(conn, browse_sql(empty_clause, True), (*empty_params, 10, 0))

    assert "files_mtime_idx" in date_plan
    assert "files_mtime_idx" in empty_plan


def test_fresh_database_has_files_mtime_idx(conn: IndexConnection) -> None:
    row = conn.execute(
        "SELECT tbl_name FROM sqlite_master WHERE type = 'index' AND name = 'files_mtime_idx'"
    ).fetchone()
    assert row is not None
    assert str(row[0]) == "files"
