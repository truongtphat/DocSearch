"""File-level search: one entry per matching file instead of one per page (M8-T11).

The rules follow the per-page engine (``search/engine.py``): files with an exact-tier page come
first, ranked by their best exact rank (paged in SQL). Files that only have fuzzy pages come
after them, in the order of their best fuzzy page. A fuzzy page of a file that is already in the
exact tier joins that file's group. Only the files on the requested page get their pages read.
The store is injected, so tests can use a fake; no SQL lives here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.common.timing import Stopwatch
from docsearch.domain.models import MAX_HITS_PER_FILE, FileRank, MatchScope, PageMatch
from docsearch.domain.search_spec import SortOrder
from docsearch.search.engine import (
    DEFAULT_PAGE_SIZE,
    MatchStore,
    check_paging,
    fuzzy_page_ids,
    scope_from_filters,
)
from docsearch.search.fts import MatchPlan


@dataclass(frozen=True, slots=True)
class FileMatches:
    """The matches of one file on the requested page.

    Attributes:
        file_id: Database id of the file.
        units: Numbers of all matching units of the file (exact and fuzzy), ascending.
        hit_count: ``len(units)``.
        matches: At most ``MAX_HITS_PER_FILE`` pages, best first. The first one is the best.
    """

    file_id: int
    units: tuple[int, ...]
    hit_count: int
    matches: tuple[PageMatch, ...]


@dataclass(frozen=True, slots=True)
class FileEngineResult:
    """One page of file groups with the totals and the time the search took.

    Attributes:
        groups: The files on the requested page, in rank order.
        total_files: Number of files with a match, over all pages.
        total_hits: Number of matching pages (exact plus fuzzy), as ``run_search`` counts them.
        page: 1-based page number that was requested.
        page_size: Number of files per page.
        elapsed: Seconds spent in the database calls.
    """

    groups: tuple[FileMatches, ...]
    total_files: int
    total_hits: int
    page: int
    page_size: int
    elapsed: float


@dataclass(frozen=True, slots=True)
class _FuzzyTier:
    """The fuzzy pages of a search, grouped by file, in fuzzy rank order.

    Attributes:
        page_ids: File id -> its fuzzy page ids, best first.
        numbers: File id -> the unit numbers of those pages.
        only_files: Files with fuzzy pages and no exact page, in order of their best fuzzy page.
        count: Number of fuzzy pages in all.
    """

    page_ids: dict[int, tuple[int, ...]]
    numbers: dict[int, tuple[int, ...]]
    only_files: tuple[int, ...]
    count: int


def _load_fuzzy_tier(
    store: MatchStore, plan: MatchPlan, scope: MatchScope, fuzzy_ids: Sequence[int]
) -> _FuzzyTier:
    """Group the fuzzy page ids by file and find the files that have no exact page."""
    if not fuzzy_ids:
        return _FuzzyTier(page_ids={}, numbers={}, only_files=(), count=0)
    locations = store.page_locations(fuzzy_ids)
    pages: dict[int, list[int]] = {}
    numbers: dict[int, list[int]] = {}
    for page_id in fuzzy_ids:
        if page_id not in locations:
            continue
        file_id, number = locations[page_id]
        pages.setdefault(file_id, []).append(page_id)
        numbers.setdefault(file_id, []).append(number)
    exact = store.file_ids_with_match(plan.table, plan.match, scope, list(pages))
    only = tuple(file_id for file_id in pages if file_id not in exact)
    return _FuzzyTier(
        page_ids={fid: tuple(ids) for fid, ids in pages.items()},
        numbers={fid: tuple(nums) for fid, nums in numbers.items()},
        only_files=only,
        count=len(fuzzy_ids),
    )


def _fuzzy_extra(
    store: MatchStore, tier: _FuzzyTier, file_id: int, room: int
) -> tuple[PageMatch, ...]:
    """Up to ``room`` fuzzy pages of an exact-tier file, best first."""
    ids = tier.page_ids.get(file_id, ())[: max(room, 0)]
    return store.fetch_pages(ids) if ids else ()


def _exact_groups(
    store: MatchStore,
    plan: MatchPlan,
    scope: MatchScope,
    tier: _FuzzyTier,
    rows: Sequence[FileRank],
) -> tuple[FileMatches, ...]:
    """Groups of the exact-tier files on this page, with their fuzzy pages merged in."""
    if not rows:
        return ()
    file_ids = [row.file_id for row in rows]
    pairs = store.fetch_in_files(
        plan.table, plan.match, scope, file_ids, per_file=MAX_HITS_PER_FILE
    )
    by_file: dict[int, list[PageMatch]] = {file_id: [] for file_id in file_ids}
    for file_id, match in pairs:
        by_file[file_id].append(match)
    groups: list[FileMatches] = []
    for row in rows:
        exact = tuple(by_file[row.file_id])
        extra = _fuzzy_extra(store, tier, row.file_id, MAX_HITS_PER_FILE - len(exact))
        units = tuple(sorted({*row.units, *tier.numbers.get(row.file_id, ())}))
        groups.append(
            FileMatches(
                file_id=row.file_id,
                units=units,
                hit_count=len(units),
                matches=(*exact, *extra),
            )
        )
    return tuple(groups)


def _fuzzy_only_groups(
    store: MatchStore, tier: _FuzzyTier, file_ids: Sequence[int]
) -> tuple[FileMatches, ...]:
    """Groups of files that only have fuzzy pages; their first fuzzy page is the best."""
    groups: list[FileMatches] = []
    for file_id in file_ids:
        matches = store.fetch_pages(tier.page_ids[file_id][:MAX_HITS_PER_FILE])
        units = tuple(sorted(tier.numbers[file_id]))
        groups.append(
            FileMatches(file_id=file_id, units=units, hit_count=len(units), matches=matches)
        )
    return tuple(groups)


def run_file_search(
    store: MatchStore,
    plan: MatchPlan,
    *,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    order: SortOrder = SortOrder.RELEVANCE,
) -> FileEngineResult:
    """Group the matches of ``plan`` by file and fetch the requested page of files.

    ``order`` sorts the exact-tier files (relevance by default, or newest or oldest by file
    modified time, D-080). Fuzzy-only files follow them in their own order, as OCR-typo matches
    do in ``run_search``. ``total_hits`` is the per-page total of :func:`run_search` (exact pages
    plus fuzzy pages). Raises :class:`QueryError` for bad paging, as ``run_search`` does.
    """
    check_paging(page, page_size)
    scope = scope_from_filters(plan.filters)
    offset = (page - 1) * page_size
    with Stopwatch() as clock:
        exact_pages = store.count(plan.table, plan.match, scope)
        exact_files = store.count_files(plan.table, plan.match, scope)
        tier = _load_fuzzy_tier(store, plan, scope, fuzzy_page_ids(store, plan, scope))
        groups = _page_groups(
            store,
            plan,
            scope,
            tier,
            exact_files=exact_files,
            offset=offset,
            size=page_size,
            order=order,
        )
    return FileEngineResult(
        groups=groups,
        total_files=exact_files + len(tier.only_files),
        total_hits=exact_pages + tier.count,
        page=page,
        page_size=page_size,
        elapsed=clock.elapsed,
    )


def _page_groups(
    store: MatchStore,
    plan: MatchPlan,
    scope: MatchScope,
    tier: _FuzzyTier,
    *,
    exact_files: int,
    offset: int,
    size: int,
    order: SortOrder,
) -> tuple[FileMatches, ...]:
    """The groups from ``offset``: exact-tier files (in ``order``) first, then fuzzy-only files."""
    rows: tuple[FileRank, ...] = ()
    if offset < exact_files:
        rows = store.fetch_files(
            plan.table, plan.match, scope, limit=size, offset=offset, order=order
        )
    room = size - len(rows)
    start = max(0, offset - exact_files)
    only = tier.only_files[start : start + room] if room > 0 else ()
    exact = _exact_groups(store, plan, scope, tier, rows)
    return (*exact, *_fuzzy_only_groups(store, tier, only))
