"""Search engine: runs a :class:`MatchPlan` through a :class:`MatchStore` and pages it (M2-T10).

The engine holds no SQL. It turns the filters into a :class:`MatchScope` (calendar days become
local-midnight timestamps of ``files.mtime_ns``), asks the store for the total and for one page
of ranked matches, and times the call. The store is injected, so tests can use a fake; the
SQLite store lives in ``index/search_queries.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Protocol

from docsearch.common.timing import Stopwatch
from docsearch.domain.models import MatchScope, PageMatch
from docsearch.search.fts import MatchPlan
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
        self, table: str, match: str, scope: MatchScope, *, limit: int, offset: int
    ) -> tuple[PageMatch, ...]:
        """Matching pages ordered best first, starting at ``offset``, at most ``limit`` of them."""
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


def run_search(
    store: MatchStore,
    plan: MatchPlan,
    *,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> EngineResult:
    """Count the matches of ``plan`` and fetch the requested page of them.

    The count is always exact. The page is skipped when nothing matches.
    """
    check_paging(page, page_size)
    scope = scope_from_filters(plan.filters)
    with Stopwatch() as clock:
        total = store.count(plan.table, plan.match, scope)
        matches: tuple[PageMatch, ...] = ()
        if total:
            matches = store.fetch(
                plan.table,
                plan.match,
                scope,
                limit=page_size,
                offset=(page - 1) * page_size,
            )
    return EngineResult(
        matches=matches,
        total=total,
        page=page,
        page_size=page_size,
        elapsed=clock.elapsed,
    )
