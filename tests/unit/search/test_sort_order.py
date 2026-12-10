"""Sort order of search results: relevance (default), newest or oldest (M11-T03, D-080)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import SortOrder
from docsearch.index.db import IndexConnection
from docsearch.index.search_queries import SqlMatchStore
from docsearch.search.engine import run_search
from docsearch.search.file_groups import run_file_search
from docsearch.search.fts import MatchPlan
from docsearch.search.query import FilterSpec, SearchMode
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

F_A = Path("D:\\Demo\\HopDong\\a.pdf")  # middle time, one page
F_B = Path("D:\\Demo\\HopDong\\b.pdf")  # oldest, one page with the best rank
F_C = Path("D:\\Demo\\HopDong\\c.docx")  # newest, two pages (3 ranks above 4)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_index(tmp_path)
    add_file(
        connection,
        F_B,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 1, 1),
        pages=[make_page(2, "hop dong hop dong hop dong")],
    )
    add_file(
        connection,
        F_A,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 3, 1),
        pages=[make_page(1, "hop dong")],
    )
    add_file(
        connection,
        F_C,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2024, 6, 1),
        pages=[
            make_page(3, "hop dong hop dong"),
            make_page(4, "hop dong ghi chu rat dai khong lien quan gi"),
        ],
    )
    yield connection
    connection.close()


def _plan() -> MatchPlan:
    return MatchPlan(
        table="pages_fts",
        match='"hop" AND "dong"',
        filters=FilterSpec(),
        mode=SearchMode.NORMAL,
    )


def _hits(conn: IndexConnection, order: SortOrder) -> list[tuple[Path, int]]:
    result = run_search(SqlMatchStore(conn), _plan(), order=order)
    return [(match.file_path, match.number) for match in result.matches]


def _group_paths(conn: IndexConnection, order: SortOrder) -> list[Path]:
    result = run_file_search(SqlMatchStore(conn), _plan(), order=order)
    return [group.matches[0].file_path for group in result.groups]


def test_relevance_matches_the_default_order(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    default = run_search(store, _plan())
    relevance = run_search(store, _plan(), order=SortOrder.RELEVANCE)
    assert [m.number for m in relevance.matches] == [m.number for m in default.matches]
    assert relevance.total == default.total == 4
    scores = [match.score for match in relevance.matches]
    assert scores == sorted(scores, reverse=True)


def test_newest_orders_hits_by_file_time_descending(conn: IndexConnection) -> None:
    assert _hits(conn, SortOrder.NEWEST) == [(F_C, 3), (F_C, 4), (F_A, 1), (F_B, 2)]


def test_oldest_orders_hits_by_file_time_ascending(conn: IndexConnection) -> None:
    assert _hits(conn, SortOrder.OLDEST) == [(F_B, 2), (F_A, 1), (F_C, 3), (F_C, 4)]


def test_file_groups_follow_the_sort_order(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    relevance = run_file_search(store, _plan())
    newest = run_file_search(store, _plan(), order=SortOrder.NEWEST)
    oldest = run_file_search(store, _plan(), order=SortOrder.OLDEST)

    assert _group_paths(conn, SortOrder.NEWEST) == [F_C, F_A, F_B]
    assert _group_paths(conn, SortOrder.OLDEST) == [F_B, F_A, F_C]
    assert newest.total_files == oldest.total_files == relevance.total_files == 3
    assert newest.total_hits == oldest.total_hits == relevance.total_hits == 4


def test_newest_paging_gives_different_files_per_page(conn: IndexConnection) -> None:
    store = SqlMatchStore(conn)
    pages: list[list[Path]] = []
    for page in (1, 2, 3):
        result = run_file_search(store, _plan(), page=page, page_size=1, order=SortOrder.NEWEST)
        pages.append([group.matches[0].file_path for group in result.groups])
    assert pages == [[F_C], [F_A], [F_B]]
    assert pages[0] != pages[1]
