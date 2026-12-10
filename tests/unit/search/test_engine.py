"""Search engine: paging, totals, filter conversion and paging errors, fake store (M2-T10)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import MatchScope, PageMatch
from docsearch.domain.search_spec import SortOrder
from docsearch.search.engine import (
    MAX_PAGE_SIZE,
    local_midnight_ns,
    run_search,
    scope_from_filters,
)
from docsearch.search.fts import MatchPlan
from docsearch.search.query import FilterSpec, QueryError, SearchMode

NS = 1_000_000_000


def _match(number: int) -> PageMatch:
    return PageMatch(
        file_path=Path("D:\\Tai lieu\\a.pdf"),
        kind=FileKind.PDF,
        number=number,
        text_original="hợp đồng",
        text_search="hop dong",
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


@dataclass
class FakeStore:
    """Holds ``total`` matches and records every call."""

    total: int
    calls: list[tuple[str, str, str, int, int]] = field(default_factory=list)
    scopes: list[MatchScope] = field(default_factory=list)

    def count(self, table: str, match: str, scope: MatchScope) -> int:
        self.calls.append(("count", table, match, 0, 0))
        self.scopes.append(scope)
        return self.total

    def fetch(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        *,
        limit: int,
        offset: int,
        order: SortOrder = SortOrder.RELEVANCE,
    ) -> tuple[PageMatch, ...]:
        self.calls.append(("fetch", table, match, limit, offset))
        numbers = range(offset + 1, min(offset + limit, self.total) + 1)
        return tuple(_match(number) for number in numbers)


def _plan(filters: FilterSpec | None = None) -> MatchPlan:
    return MatchPlan(
        table="pages_fts",
        match='"hop" AND "dong"',
        filters=filters or FilterSpec(),
        mode=SearchMode.NORMAL,
    )


def test_total_counts_all_matches_and_page_holds_the_requested_slice() -> None:
    store = FakeStore(total=23)
    result = run_search(store, _plan(), page=3, page_size=10)
    assert result.total == 23
    assert [m.number for m in result.matches] == [21, 22, 23]
    assert store.calls[-1] == ("fetch", "pages_fts", '"hop" AND "dong"', 10, 20)


def test_first_page_starts_at_offset_zero() -> None:
    store = FakeStore(total=5)
    result = run_search(store, _plan(), page=1, page_size=2)
    assert store.calls[-1] == ("fetch", "pages_fts", '"hop" AND "dong"', 2, 0)
    assert [m.number for m in result.matches] == [1, 2]
    assert (result.page, result.page_size) == (1, 2)


def test_no_fetch_when_nothing_matches() -> None:
    store = FakeStore(total=0)
    result = run_search(store, _plan())
    assert result.total == 0
    assert result.matches == ()
    assert [call[0] for call in store.calls] == ["count"]


def test_page_past_the_end_is_empty_but_total_is_kept() -> None:
    result = run_search(FakeStore(total=4), _plan(), page=9, page_size=10)
    assert result.matches == ()
    assert result.total == 4


def test_elapsed_time_is_not_negative() -> None:
    assert run_search(FakeStore(total=1), _plan()).elapsed >= 0.0


@pytest.mark.parametrize(("page", "size"), [(0, 10), (-1, 10), (1, 0), (1, MAX_PAGE_SIZE + 1)])
def test_bad_paging_raises_query_error(page: int, size: int) -> None:
    with pytest.raises(QueryError):
        run_search(FakeStore(total=1), _plan(), page=page, page_size=size)


def test_local_midnight_matches_the_naive_local_clock() -> None:
    expected = int(datetime(2024, 3, 15).timestamp()) * NS
    assert local_midnight_ns(date(2024, 3, 15)) == expected


def test_year_filter_becomes_a_half_open_local_day_range() -> None:
    spec = FilterSpec(modified_from=date(2023, 1, 1), modified_to=date(2023, 12, 31))
    scope = scope_from_filters(spec)
    assert scope.modified_from_ns == local_midnight_ns(date(2023, 1, 1))
    assert scope.modified_to_ns == local_midnight_ns(date(2024, 1, 1))


def test_filters_without_dates_leave_bounds_open() -> None:
    scope = scope_from_filters(FilterSpec(folder="D:\\Tai lieu", kinds=("pdf",)))
    assert scope == MatchScope(folder="D:\\Tai lieu", kinds=("pdf",))


def test_run_search_passes_the_scope_to_the_store() -> None:
    store = FakeStore(total=0)
    run_search(store, _plan(FilterSpec(folder="D:\\Tai lieu", kinds=("docx",))))
    assert store.scopes == [MatchScope(folder="D:\\Tai lieu", kinds=("docx",))]
