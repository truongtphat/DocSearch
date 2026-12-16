"""Contracts of the search view model (M11-T07 moved them here to keep ``search_vm`` small).

The protocols the view model needs from its collaborators, the request it runs and the outcomes
it returns. ``search_vm`` re-exports every name, so existing imports keep working.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from docsearch.domain.models import CorpusCounts
from docsearch.domain.search_spec import DEFAULT_MATCH, Period, SearchOptions, SortOrder
from docsearch.domain.status import StatusReport
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.search import FileSearchResult, SearchResult

_NO_OPTIONS = SearchOptions()


class SearchBackend(Protocol):
    """The part of ``SearchService`` the view model uses."""

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        """One page of hits; raises ``DocSearchError`` subclasses on bad input."""
        ...

    def is_browse(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
    ) -> bool:
        """True when ``text`` is a browse (filters, no words); opens no index (M11-T13)."""
        ...

    def browse_hits(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
        sort: SortOrder = SortOrder.RELEVANCE,
        page: int = 1,
        page_size: int = PAGE_SIZE,
    ) -> SearchResult:
        """One page of browsed files as hits, one per file (M11-T13); raises on bad input."""
        ...

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = DEFAULT_MATCH,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> FileSearchResult:
        """One page of file groups (M8-T12); raises ``DocSearchError`` subclasses."""
        ...

    def corpus_counts(self) -> CorpusCounts:
        """How many files and pages the index holds."""
        ...


class RecentRecorder(Protocol):
    """Remembers a search that ran as a recent one (the saved-search service, M5-T06)."""

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        """Store the search. Called off the UI thread."""
        ...


class StatusSource(Protocol):
    """The part of ``StatusService`` the view model uses."""

    def snapshot(self) -> StatusReport:
        """The status report of the index."""
        ...


class Runner(Protocol):
    """Runs ``work`` (possibly on another thread), then calls ``done`` with its result."""

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Run ``work`` and deliver its result to ``done``."""
        ...


@dataclass(frozen=True, slots=True)
class SearchRequest:
    """What one search asks for. Captured when the search starts. ``grouped``: file groups.
    ``browse``: a browse of files (no words), always a flat list (M11-T13)."""

    text: str
    mode: SearchMode
    filters: FilterSpec | None
    grouped: bool = False
    options: SearchOptions = field(default_factory=SearchOptions)
    browse: bool = False


@dataclass(frozen=True, slots=True)
class PageOutcome:
    """A page of hits or file groups, or the error key when the search failed."""

    page: int
    result: SearchResult | FileSearchResult | None = None
    error: str | None = None
    browse: bool = False


@dataclass(frozen=True, slots=True)
class Summary:
    """Index-wide figures: the file and page counts and the files still waiting for OCR."""

    corpus: CorpusCounts | None
    incomplete: int | None
    error: str | None = None
