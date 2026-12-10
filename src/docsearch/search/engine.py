"""Search engine: runs a :class:`MatchPlan` through a :class:`MatchStore` and pages it (M2-T10).

The engine holds no SQL. It turns the filters into a :class:`MatchScope` (calendar days become
local-midnight timestamps of ``files.mtime_ns``), asks the store for the total and for one page
of ranked matches, and times the call. The store is injected, so tests can use a fake; the
SQLite store lives in ``index/search_queries.py``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Protocol

from docsearch.common.timing import Stopwatch
from docsearch.domain.models import FileRank, FuzzyCandidate, FuzzyTerm, MatchScope, PageMatch
from docsearch.domain.search_spec import SortOrder
from docsearch.search.fts import MatchPlan
from docsearch.search.fuzzy import rank_fuzzy
from docsearch.search.query import FilterSpec, QueryError

DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100
_NS_PER_SECOND = 1_000_000_000


class MatchStore(Protocol):
    """What the engine needs from the database. ``table`` and ``match`` come from a MatchPlan."""

    def count(self, table: str, match: str, scope: MatchScope) -> int:
        """Number of matching pages within ``scope``."""
        ...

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
        """Matching pages in ``order`` (best first by default), at most ``limit`` of them."""
        ...

    def fuzzy_candidates(
        self, match: str, scope: MatchScope, fuzzy: tuple[FuzzyTerm, ...]
    ) -> Iterable[FuzzyCandidate]:
        """Pages outside the exact tier that may match fuzzily (M3-T10), at most a fixed number."""
        ...

    def fetch_pages(self, page_ids: Sequence[int]) -> tuple[PageMatch, ...]:
        """The pages with these ids, in the same order (M3-T10)."""
        ...

    def count_files(self, table: str, match: str, scope: MatchScope) -> int:
        """Number of files with a matching page within ``scope`` (M8-T11)."""
        ...

    def fetch_files(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        *,
        limit: int,
        offset: int,
        order: SortOrder = SortOrder.RELEVANCE,
    ) -> tuple[FileRank, ...]:
        """Files with matching pages in ``order`` (best file first by default), from ``offset``."""
        ...

    def fetch_in_files(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        file_ids: Sequence[int],
        *,
        per_file: int,
    ) -> tuple[tuple[int, PageMatch], ...]:
        """The best ``per_file`` matching pages of each file, as (file id, page) pairs (M8-T11)."""
        ...

    def file_ids_with_match(
        self, table: str, match: str, scope: MatchScope, file_ids: Sequence[int]
    ) -> frozenset[int]:
        """The ids among ``file_ids`` that have a matching page within ``scope`` (M8-T11)."""
        ...

    def page_locations(self, page_ids: Sequence[int]) -> dict[int, tuple[int, int]]:
        """Page id -> (file id, unit number) for these pages (M8-T11)."""
        ...


@dataclass(frozen=True, slots=True)
class EngineResult:
    """One page of ranked matches with the total count and the time the search took.

    Attributes:
        matches: The pages on the requested page, best first.
        total: Number of matching pages over all pages of results.
        page: 1-based page number that was requested.
        page_size: Number of results per page.
        elapsed: Seconds spent in the database calls.
    """

    matches: tuple[PageMatch, ...]
    total: int
    page: int
    page_size: int
    elapsed: float


def local_midnight_ns(day: date) -> int:
    """Start of ``day`` in local time, as nanoseconds since the Unix epoch."""
    midnight = datetime.combine(day, time.min).astimezone()
    return int(midnight.timestamp()) * _NS_PER_SECOND


def scope_from_filters(spec: FilterSpec) -> MatchScope:
    """Plain filter values for the store. The end date is inclusive (next midnight is the end)."""
    start = None if spec.modified_from is None else local_midnight_ns(spec.modified_from)
    end = None
    if spec.modified_to is not None:
        end = local_midnight_ns(spec.modified_to + timedelta(days=1))
    return MatchScope(
        folder=spec.folder,
        kinds=spec.kinds,
        modified_from_ns=start,
        modified_to_ns=end,
    )


def check_paging(page: int, page_size: int) -> None:
    """Raise :class:`QueryError` unless ``page`` >= 1 and ``1 <= page_size <= MAX_PAGE_SIZE``."""
    if page < 1:
        raise QueryError("page number must be 1 or more")
    if not 1 <= page_size <= MAX_PAGE_SIZE:
        raise QueryError(f"page size must be between 1 and {MAX_PAGE_SIZE}")


def fuzzy_page_ids(store: MatchStore, plan: MatchPlan, scope: MatchScope) -> list[int]:
    """Ids of the fuzzy tier, best first. Empty unless some term has candidate trigrams."""
    if not any(term.candidates for term in plan.fuzzy):
        return []
    return rank_fuzzy(store.fuzzy_candidates(plan.match, scope, plan.fuzzy), plan.fuzzy)


def _page_of(
    store: MatchStore,
    plan: MatchPlan,
    *,
    scope: MatchScope,
    exact_total: int,
    fuzzy_ids: Sequence[int],
    offset: int,
    size: int,
    order: SortOrder,
) -> tuple[PageMatch, ...]:
    """One page of results: exact hits first (in ``order``), then the fuzzy tier."""
    matches: tuple[PageMatch, ...] = ()
    if offset < exact_total:
        matches = store.fetch(plan.table, plan.match, scope, limit=size, offset=offset, order=order)
    room = size - len(matches)
    start = max(0, offset - exact_total)
    if room > 0 and start < len(fuzzy_ids):
        matches = (*matches, *store.fetch_pages(fuzzy_ids[start : start + room]))
    return matches


def run_search(
    store: MatchStore,
    plan: MatchPlan,
    *,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    order: SortOrder = SortOrder.RELEVANCE,
) -> EngineResult:
    """Count the matches of ``plan`` and fetch the requested page of them.

    The count is always exact. Exact hits come first, sorted by ``order`` (relevance by
    default; newest or oldest by file modified time, D-080). A fuzzy plan adds the fuzzy tier
    after them (M3-T10) in its own order, so OCR-typo matches follow the exact matches. The
    page is skipped when nothing matches.
    """
    check_paging(page, page_size)
    scope = scope_from_filters(plan.filters)
    offset = (page - 1) * page_size
    with Stopwatch() as clock:
        exact_total = store.count(plan.table, plan.match, scope)
        fuzzy_ids = fuzzy_page_ids(store, plan, scope)
        total = exact_total + len(fuzzy_ids)
        matches: tuple[PageMatch, ...] = ()
        if total:
            matches = _page_of(
                store,
                plan,
                scope=scope,
                exact_total=exact_total,
                fuzzy_ids=fuzzy_ids,
                offset=offset,
                size=page_size,
                order=order,
            )
    return EngineResult(
        matches=matches,
        total=total,
        page=page,
        page_size=page_size,
        elapsed=clock.elapsed,
    )
