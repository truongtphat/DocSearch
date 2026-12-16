"""Search service: parse the search text, run it on ``index.db`` and build the hits (M2-T10).

``SearchService.search`` is the only search API the interfaces use. It opens the index for one
call and closes it again. Each hit carries the file, its page or section label, the source of
the text (text layer or OCR), the OCR confidence when there is one, and a snippet of the
original text with the matched words highlighted. Invalid input raises :class:`QueryError`
before the index is opened.

A query with no words but a filter is a browse (M11-T04): :meth:`SearchService.browse` lists
the files, and :meth:`SearchService.is_browse` tells the interfaces which one to call.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date

from docsearch.config.settings import Settings
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_spec import DEFAULT_MATCH, Period, SortOrder
from docsearch.index.browse_queries import SqlBrowseStore
from docsearch.index.db import IndexConnection
from docsearch.index.search_queries import SqlMatchStore
from docsearch.search.browse import BrowseResult as BrowseResult  # noqa: PLC0414 - re-export
from docsearch.search.browse import is_browse as query_is_browse
from docsearch.search.browse import run_browse
from docsearch.search.engine import DEFAULT_PAGE_SIZE, check_paging, run_search
from docsearch.search.file_groups import run_file_search
from docsearch.search.fts import MatchPlan, build_plan
from docsearch.search.periods import period_bounds as period_bounds  # noqa: PLC0414 - re-export
from docsearch.search.query import (
    FilterSpec,
    MatchType,
    Query,
    QueryParser,
    SearchMode,
)
from docsearch.search.query import QueryError as QueryError  # noqa: PLC0414 - re-export
from docsearch.services.indexing import open_default_index
from docsearch.services.search_support import (
    browsed_hit,
    build_file_group,
    build_hit,
    with_folder_normalized,
    with_period,
)
from docsearch.services.search_support import (
    build_filters as build_filters,  # noqa: PLC0414 - re-export
)
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages.base import LanguagePack
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import split_terms

# File types a user can pick in a search (CLI ``--type`` and the GUI type filter).
FILE_TYPES: tuple[str, ...] = ("pdf", "docx", "doc")


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One page of hits for a search.

    Attributes:
        hits: Hits on the requested page, best first.
        total: Number of matching pages over all pages.
        page: 1-based page number.
        page_size: Hits per page.
        elapsed: Seconds the search took (database time).
        filters: The filters used, dates after any period or inline ``date:`` (M11-T05).
    """

    hits: tuple[SearchHit, ...]
    total: int
    page: int
    page_size: int
    elapsed: float
    filters: FilterSpec = field(default_factory=FilterSpec)


@dataclass(frozen=True, slots=True)
class FileSearchResult:
    """One page of file groups for a search (M8-T11).

    Attributes:
        groups: Files on the requested page, in rank order.
        total_files: Number of files with a match, over all pages.
        total_hits: Number of matching pages over all pages (the total of ``SearchResult``).
        page: 1-based page number.
        page_size: Files per page.
        elapsed: Seconds the search took (database time).
        filters: The filters used, dates after any period or inline ``date:`` (M11-T05).
    """

    groups: tuple[FileGroup, ...]
    total_files: int
    total_hits: int
    page: int
    page_size: int
    elapsed: float
    filters: FilterSpec = field(default_factory=FilterSpec)


class SearchService:
    """Search over the index. One instance serves many searches; each opens its own connection."""

    def __init__(
        self,
        settings: Settings,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        packs: Sequence[LanguagePack] | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        enabled = languages.builtin_registry().enabled(settings.languages)
        chosen = enabled if packs is None else tuple(packs)
        self._normalizer = Normalizer(chosen)
        self._parser = QueryParser(self._normalizer, FinanceTokenizer(chosen), today=today)
        self._connect = connect
        self._today = today

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        """Run ``text`` as a search. Raises :class:`QueryError` for a bad query or paging."""
        query, plan = self._plan_query(
            text, mode, filters, page, page_size, match=match, period=period
        )
        found = self._with_store(
            lambda store: run_search(store, plan, page=page, page_size=page_size, order=sort),
            SqlMatchStore,
        )
        words, sequences = split_terms(term.text for term in query.terms)
        hits = tuple(
            build_hit(item, query, words, sequences, self._normalizer) for item in found.matches
        )
        return SearchResult(
            hits=hits,
            total=found.total,
            page=found.page,
            page_size=found.page_size,
            elapsed=found.elapsed,
            filters=query.filters,
        )

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> FileSearchResult:
        """Run ``text`` and group the matches by file (M8-T11). Same rules and errors as search."""
        query, plan = self._plan_query(
            text, mode, filters, page, page_size, match=match, period=period
        )
        found = self._with_store(
            lambda store: run_file_search(store, plan, page=page, page_size=page_size, order=sort),
            SqlMatchStore,
        )
        words, sequences = split_terms(term.text for term in query.terms)
        groups = tuple(
            build_file_group(group, query, words, sequences, self._normalizer)
            for group in found.groups
        )
        return FileSearchResult(
            groups=groups,
            total_files=found.total_files,
            total_hits=found.total_hits,
            page=found.page,
            page_size=found.page_size,
            elapsed=found.elapsed,
            filters=query.filters,
        )

    def is_browse(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
    ) -> bool:
        """True when ``text`` is a browse: no words, a filter. Opens no index."""
        query = self._parse(text, filters, period, match=MatchType.ALL)
        return query_is_browse(query)

    def browse(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
        sort: SortOrder = SortOrder.RELEVANCE,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> BrowseResult:
        """List the files that match the filters of a query with no words (M11-T04).

        Raises :class:`QueryError` when the text has words, when no filter is given, or when the
        paging is bad. The index is opened only after these checks.
        """
        check_paging(page, page_size)
        query = self._parse(text, filters, period, match=MatchType.ALL)
        if not query.is_empty:
            raise QueryError("a browse takes filters only")
        if query.filters.is_empty:
            raise QueryError("nothing to search for")
        return self._with_store(
            lambda store: run_browse(
                store, query.filters, order=sort, page=page, page_size=page_size
            ),
            SqlBrowseStore,
        )

    def browse_hits(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
        sort: SortOrder = SortOrder.RELEVANCE,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> SearchResult:
        """The browse of :meth:`browse` as hits, one per file, so a list can show it (M11-T13).

        Same arguments and errors as :meth:`browse`.
        """
        result = self.browse(
            text, filters=filters, period=period, sort=sort, page=page, page_size=page_size
        )
        return SearchResult(
            hits=tuple(browsed_hit(file) for file in result.files),
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            elapsed=result.elapsed,
            filters=result.filters,
        )

    def _parse(
        self,
        text: str,
        filters: FilterSpec | None,
        period: Period | None,
        *,
        match: MatchType,
        mode: SearchMode = SearchMode.NORMAL,
    ) -> Query:
        """Parse ``text``. ``period`` sets the dates first; ``today`` is read only for a period."""
        dated = with_period(filters, period, self._today()) if period is not None else filters
        return self._parser.parse(
            text, mode=mode, filters=with_folder_normalized(dated), match=match
        )

    def _plan_query(
        self,
        text: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        page: int,
        page_size: int,
        *,
        match: MatchType,
        period: Period | None,
    ) -> tuple[Query, MatchPlan]:
        """Check the paging, parse ``text`` and build its match plan. Opens no index."""
        check_paging(page, page_size)
        query = self._parse(text, filters, period, match=match, mode=mode)
        return query, build_plan(query)

    def _with_store[S, T](
        self, run: Callable[[S], T], make_store: Callable[[IndexConnection], S]
    ) -> T:
        """Run ``run`` on a store over one connection, closed afterwards."""
        conn = self._connect()
        try:
            return run(make_store(conn))
        finally:
            conn.close()

    def corpus_counts(self) -> CorpusCounts:
        """How many files and pages the index holds (the "searched N files" line)."""
        conn = self._connect()
        try:
            return SqlMatchStore(conn).corpus_counts()
        finally:
            conn.close()
