"""Browse by date, folder and type: files listed when a query has no words (M11-T03).

A query with words is a search (``search/engine.py``). A query with no words but at least one
filter is a browse: the files are listed newest first by default, one page at a time, with no
page text. The engine holds no SQL; the store is injected (``index/browse_queries.py``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from docsearch.common.timing import Stopwatch
from docsearch.domain.models import MatchScope
from docsearch.domain.search_spec import BrowsedFile, FilterSpec, SortOrder
from docsearch.search.engine import DEFAULT_PAGE_SIZE, check_paging, scope_from_filters
from docsearch.search.query import Query, QueryError


class BrowseStore(Protocol):
    """What a browse needs from the database. Files only; no pages are read."""

    def count_browse(self, scope: MatchScope) -> int:
        """Number of files with stored pages inside ``scope``."""
        ...

    def fetch_browse(
        self, scope: MatchScope, *, newest_first: bool, limit: int, offset: int
    ) -> tuple[BrowsedFile, ...]:
        """One page of those files, newest first (or oldest first), from ``offset``."""
        ...


@dataclass(frozen=True, slots=True)
class BrowseResult:
    """One page of browsed files with the total count and the time the browse took.

    Attributes:
        files: The files on the requested page, in the requested order.
        total: Number of files that match, over all pages.
        page: 1-based page number that was requested.
        page_size: Number of files per page.
        elapsed: Seconds spent in the database calls.
        filters: The filters that were browsed (M11-T05).
    """

    files: tuple[BrowsedFile, ...]
    total: int
    page: int
    page_size: int
    elapsed: float
    filters: FilterSpec = field(default_factory=FilterSpec)


def is_browse(query: Query) -> bool:
    """True when the query has no words and at least one filter (a browse, not a search)."""
    return query.is_empty and not query.filters.is_empty


def run_browse(
    store: BrowseStore,
    filters: FilterSpec,
    *,
    order: SortOrder = SortOrder.NEWEST,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> BrowseResult:
    """Count the files that match ``filters`` and fetch the requested page of them.

    ``RELEVANCE`` has no meaning without words, so it lists newest first, as ``NEWEST`` does.
    ``OLDEST`` lists the oldest first. Raises :class:`QueryError` when no filter is given or the
    paging is bad. The page is skipped when nothing matches.
    """
    check_paging(page, page_size)
    if filters.is_empty:
        raise QueryError("nothing to search for")
    scope = scope_from_filters(filters)
    newest_first = order is not SortOrder.OLDEST
    offset = (page - 1) * page_size
    with Stopwatch() as clock:
        total = store.count_browse(scope)
        files: tuple[BrowsedFile, ...] = ()
        if total:
            files = store.fetch_browse(
                scope, newest_first=newest_first, limit=page_size, offset=offset
            )
    return BrowseResult(
        files=files,
        total=total,
        page=page,
        page_size=page_size,
        elapsed=clock.elapsed,
        filters=filters,
    )
