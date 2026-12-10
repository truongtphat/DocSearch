"""Browse engine: a query with no words and a filter lists files, newest first (M11-T03)."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import date
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import MatchScope
from docsearch.domain.search_spec import BrowsedFile, FilterSpec, SortOrder
from docsearch.index.browse_queries import SqlBrowseStore
from docsearch.search.browse import BrowseStore, is_browse, run_browse
from docsearch.search.query import QueryError, QueryParser
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

TODAY = date(2026, 12, 10)


@pytest.fixture(scope="module")
def parser() -> QueryParser:
    packs = languages.builtin_registry().enabled(("vi", "en"))
    return QueryParser(Normalizer(packs), FinanceTokenizer(packs), today=lambda: TODAY)


def _file(file_id: int) -> BrowsedFile:
    return BrowsedFile(
        file_id=file_id,
        path=Path(f"D:\\Demo\\HopDong\\{file_id}.pdf"),
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 1, file_id),
        state=FileState.COMPLETE,
        page_count=1,
    )


@dataclass
class FakeBrowseStore:
    """Holds ``total`` files and records every call."""

    total: int
    files: tuple[BrowsedFile, ...] = ()
    counts: list[MatchScope] = field(default_factory=list)
    fetches: list[tuple[bool, int, int]] = field(default_factory=list)

    def count_browse(self, scope: MatchScope) -> int:
        self.counts.append(scope)
        return self.total

    def fetch_browse(
        self, scope: MatchScope, *, newest_first: bool, limit: int, offset: int
    ) -> tuple[BrowsedFile, ...]:
        self.fetches.append((newest_first, limit, offset))
        return self.files


def test_is_browse_true_for_a_date_filter_alone(parser: QueryParser) -> None:
    query = parser.parse("year:2024")
    assert query.is_empty
    assert is_browse(query)


def test_is_browse_false_when_there_are_words(parser: QueryParser) -> None:
    assert not is_browse(parser.parse("hop dong"))
    assert not is_browse(parser.parse("hop dong year:2024"))


def test_is_browse_false_with_no_words_and_no_filter(parser: QueryParser) -> None:
    assert not is_browse(parser.parse(""))


def test_run_browse_without_filters_raises() -> None:
    store = FakeBrowseStore(total=5)
    with pytest.raises(QueryError, match="nothing to search for"):
        run_browse(store, FilterSpec())
    assert store.counts == []


@pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101)])
def test_run_browse_rejects_bad_paging(page: int, page_size: int) -> None:
    store = FakeBrowseStore(total=5)
    with pytest.raises(QueryError):
        run_browse(store, FilterSpec(kinds=("pdf",)), page=page, page_size=page_size)


def test_relevance_browses_newest_first_like_newest() -> None:
    spec = FilterSpec(kinds=("pdf",))
    relevance = FakeBrowseStore(total=1, files=(_file(1),))
    newest = FakeBrowseStore(total=1, files=(_file(1),))
    run_browse(relevance, spec, order=SortOrder.RELEVANCE)
    run_browse(newest, spec, order=SortOrder.NEWEST)
    assert relevance.fetches == newest.fetches == [(True, 10, 0)]


def test_oldest_passes_newest_first_false() -> None:
    store = FakeBrowseStore(total=1, files=(_file(1),))
    run_browse(store, FilterSpec(kinds=("pdf",)), order=SortOrder.OLDEST, page=2, page_size=5)
    assert store.fetches == [(False, 5, 5)]


def test_no_fetch_when_nothing_matches() -> None:
    store = FakeBrowseStore(total=0)
    result = run_browse(store, FilterSpec(kinds=("pdf",)))
    assert store.fetches == []
    assert result.total == 0
    assert result.files == ()


def test_result_carries_page_numbers_and_timing() -> None:
    store = FakeBrowseStore(total=12, files=(_file(3), _file(2)))
    result = run_browse(store, FilterSpec(kinds=("pdf",)), page=2, page_size=2)
    assert (result.total, result.page, result.page_size) == (12, 2, 2)
    assert [item.file_id for item in result.files] == [3, 2]
    assert result.elapsed >= 0.0


def test_browsed_file_carries_no_page_text() -> None:
    names = {item.name for item in fields(BrowsedFile)}
    assert names == {"file_id", "path", "kind", "mtime_ns", "state", "page_count"}


def test_run_browse_on_real_index_lists_files_newest_first(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        old = add_file(
            conn,
            Path("D:\\Demo\\HopDong\\a.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 2, 1),
            pages=[make_page(1, "hop dong")],
        )
        new = add_file(
            conn,
            Path("D:\\Demo\\HopDong\\b.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 3, 3),
            pages=[make_page(1, "hop dong moi")],
        )
        add_file(
            conn,
            Path("D:\\Demo\\Khac\\c.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 4, 4),
            pages=[make_page(1, "khac")],
        )
        store: BrowseStore = SqlBrowseStore(conn)
        spec = FilterSpec(folder="D:\\Demo\\HopDong")
        result = run_browse(store, spec)
        oldest = run_browse(store, spec, order=SortOrder.OLDEST)
    finally:
        conn.close()
    assert result.total == 2
    assert [item.file_id for item in result.files] == [new, old]
    assert [item.file_id for item in oldest.files] == [old, new]


def test_browse_result_carries_the_filters_used() -> None:
    spec = FilterSpec(kinds=("pdf",), modified_from=date(2024, 1, 1))
    result = run_browse(FakeBrowseStore(total=0), spec)
    assert result.filters == spec
