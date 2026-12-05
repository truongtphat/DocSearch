"""View model of the search window (M5-T03). No Qt: views draw its state.

Searches run through an injected ``runner``: ``runner(work, done)`` calls ``work`` (off the UI
thread in the app, synchronously in tests) and then ``done(result)`` on the UI thread. Every
search gets a generation number; a result that arrives after a newer search started is dropped.
An empty query clears the list. Search errors become catalog keys (``error``), never exceptions.
The index is never created here: when no index file exists, nothing is searched.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.status import StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.result_model import PAGE_SIZE, ResultModel
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from docsearch.services.search import (
    FILE_TYPES,
    FileSearchResult,
    SearchResult,
    build_filters,
)

ERROR_QUERY = "error.query"
ERROR_SEARCH = "error.search"
BANNER_KEY = "banner.still_reading"
_LOG = logging.getLogger(__name__)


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
    ) -> SearchResult:
        """One page of hits; raises ``DocSearchError`` subclasses on bad input."""
        ...

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
    ) -> FileSearchResult:
        """One page of file groups (M8-T12); raises ``DocSearchError`` subclasses."""
        ...

    def corpus_counts(self) -> CorpusCounts:
        """How many files and pages the index holds."""
        ...


class RecentRecorder(Protocol):
    """Remembers a search that ran as a recent one (the saved-search service, M5-T06)."""

    def record_recent(self, query: str, mode: SearchMode, filters: FilterSpec | None) -> None:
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
    """What one search asks for. Captured when the search starts. ``grouped``: file groups."""

    text: str
    mode: SearchMode
    filters: FilterSpec | None
    grouped: bool = False


@dataclass(frozen=True, slots=True)
class PageOutcome:
    """A page of hits or file groups, or the error key when the search failed."""

    page: int
    result: SearchResult | FileSearchResult | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class Summary:
    """Index-wide figures: the file and page counts and the files still waiting for OCR."""

    corpus: CorpusCounts | None
    incomplete: int | None
    error: str | None = None


class SearchViewModel:
    """Query, mode, filters and the paged results, with the busy and error state."""

    def __init__(
        self,
        *,
        service: SearchBackend,
        status: StatusSource,
        index_exists: Callable[[], bool],
        catalog: Catalog,
        runner: Runner,
        recent: RecentRecorder | None = None,
        grouped: bool = False,
        remember_grouped: Callable[[bool], None] | None = None,
    ) -> None:
        self._service = service
        self._status = status
        self._index_exists = index_exists
        self._catalog = catalog
        self._runner = runner
        self._recent = recent
        self._remember_grouped = remember_grouped
        self._grouped = grouped
        self._shown_grouped = False
        self._query = ""
        self._mode = SearchMode.NORMAL
        self._types: frozenset[FileKind] = frozenset()
        self._folder: Path | None = None
        self._date_from: date | None = None
        self._date_to: date | None = None
        self._generation = 0
        self._active: SearchRequest | None = None
        self._results: ResultModel[SearchHit] = ResultModel(
            lambda generation, page: self._request_page(False, generation, page)
        )
        self._files: ResultModel[FileGroup] = ResultModel(
            lambda generation, page: self._request_page(True, generation, page)
        )
        self._total_hits = 0
        self._busy = False
        self._pending = False
        self._error: str | None = None
        self._elapsed = 0.0
        self._corpus: CorpusCounts | None = None
        self._incomplete: int | None = None
        self._changed: Observable[None] = Observable()

    # --- state -----------------------------------------------------------------------------
    @property
    def query(self) -> str:
        """The search text, exactly as typed."""
        return self._query

    @property
    def mode(self) -> SearchMode:
        """How the query is matched."""
        return self._mode

    @property
    def fuzzy(self) -> bool:
        """True when small spelling differences are allowed (the fuzzy mode)."""
        return self._mode is SearchMode.FUZZY

    @property
    def types(self) -> frozenset[FileKind]:
        """File kinds to search; empty means every kind."""
        return self._types

    @property
    def folder(self) -> Path | None:
        """Folder to search in, including its subfolders; ``None`` means every folder."""
        return self._folder

    @property
    def date_from(self) -> date | None:
        """First modified day to include, or ``None``."""
        return self._date_from

    @property
    def date_to(self) -> date | None:
        """Last modified day to include, or ``None``."""
        return self._date_to

    @property
    def grouped(self) -> bool:
        """True when the next search groups the hits by file (the "Group by file" box)."""
        return self._grouped

    @property
    def showing_groups(self) -> bool:
        """True when the shown results are file groups (the last successful search grouped)."""
        return self._shown_grouped

    @property
    def results(self) -> ResultModel[SearchHit]:
        """The paged hits of the last successful ungrouped search."""
        return self._results

    @property
    def files(self) -> ResultModel[FileGroup]:
        """The paged file groups of the last successful grouped search."""
        return self._files

    @property
    def active_request(self) -> SearchRequest | None:
        """The search the shown results came from (text, mode, filters); ``None`` if none."""
        return self._active

    @property
    def current_request(self) -> SearchRequest:
        """The search the controls describe now (text, mode, filters), shown or not."""
        return self._current_request()

    @property
    def busy(self) -> bool:
        """True while a search runs."""
        return self._busy

    @property
    def pending(self) -> bool:
        """True when the query or a filter changed and :meth:`run` has not run since."""
        return self._pending

    @property
    def error(self) -> str | None:
        """Catalog key of the last error (``error.query``, ``error.search``), or ``None``."""
        return self._error

    @property
    def total(self) -> int:
        """Rows of the last successful search: files when grouped, hits otherwise."""
        return self._shown_model().total

    @property
    def total_hits(self) -> int:
        """Matching pages of the last successful search, grouped or not."""
        return self._total_hits

    @property
    def elapsed(self) -> float:
        """Seconds the last successful search took."""
        return self._elapsed

    @property
    def corpus(self) -> CorpusCounts | None:
        """Files and pages in the index; ``None`` when there is no index yet."""
        return self._corpus

    @property
    def incomplete_count(self) -> int | None:
        """Files still waiting for OCR when OCR is not finished; ``None`` when it is finished."""
        return self._incomplete

    @property
    def incomplete_banner(self) -> str | None:
        """The "index incomplete" text in the current language, or ``None`` when complete."""
        if self._incomplete is None:
            return None
        return self._catalog.t(BANNER_KEY, count=self._incomplete)

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after every change of state; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    # --- user input ------------------------------------------------------------------------
    def set_query(self, text: str) -> None:
        """Take the search text as typed; the search runs when :meth:`run` is called."""
        self._query = text
        self._mark_pending()

    def set_mode(self, mode: SearchMode) -> None:
        """Choose normal, exact or fuzzy matching."""
        self._mode = mode
        self._mark_pending()

    def set_fuzzy(self, enabled: bool) -> None:
        """Allow or refuse small spelling differences. Turning it off from fuzzy gives normal."""
        if enabled:
            self.set_mode(SearchMode.FUZZY)
        elif self._mode is SearchMode.FUZZY:
            self.set_mode(SearchMode.NORMAL)

    def set_types(self, kinds: Iterable[FileKind]) -> None:
        """Choose the file kinds to search; an empty selection searches every kind."""
        self._types = frozenset(kinds)
        self._mark_pending()

    def set_folder(self, folder: Path | None) -> None:
        """Limit the search to ``folder`` and below; ``None`` searches every folder."""
        self._folder = folder
        self._mark_pending()

    def set_grouped(self, enabled: bool) -> None:
        """Group the hits by file (True) or list one row per hit. Remembered when a saver is
        given; the search runs when :meth:`run` is called."""
        self._grouped = enabled
        self._mark_pending()
        if self._remember_grouped is not None:
            try:
                self._remember_grouped(enabled)
            except DocSearchError:
                _LOG.warning("grouping choice not saved")

    def set_dates(self, date_from: date | None, date_to: date | None) -> None:
        """Limit the search to files modified between the two days (inclusive); ``None`` = open."""
        self._date_from = date_from
        self._date_to = date_to
        self._mark_pending()

    # --- searching -------------------------------------------------------------------------
    def run(self) -> None:
        """Start a search with the current query and filters. Superseded searches are dropped."""
        self._generation += 1
        self._pending = False
        if not self._query.strip() or not self._index_exists():
            self._clear()
            return
        generation = self._generation
        request = self._current_request()
        self._busy = True
        self._error = None
        self._changed.notify(None)
        self._runner(
            lambda: self._load(request, 1),
            lambda outcome: self._first_page_done(generation, request, outcome),
        )

    def refresh_summary(self) -> None:
        """Read the file counts and the OCR state (off the UI thread); updates the banner."""
        self._runner(self._read_summary, self._apply_summary)

    def _current_request(self) -> SearchRequest:
        return SearchRequest(
            text=self._query, mode=self._mode, filters=self._filters(), grouped=self._grouped
        )

    def _shown_model(self) -> ResultModel[Any]:
        return self._files if self._shown_grouped else self._results

    def _model_for(self, grouped: bool) -> ResultModel[Any]:
        return self._files if grouped else self._results

    def _filters(self) -> FilterSpec | None:
        kinds = tuple(kind for kind in FILE_TYPES if FileKind(kind) in self._types)
        folder = None if self._folder is None else str(self._folder)
        return build_filters(
            folder=folder,
            kinds=kinds,
            modified_from=self._date_from,
            modified_to=self._date_to,
        )

    def _load(self, request: SearchRequest, page: int) -> PageOutcome:
        """Run one page of ``request``. Called on the worker thread; touches no view state."""
        size = self._model_for(request.grouped).page_size
        try:
            result: SearchResult | FileSearchResult
            if request.grouped:
                result = self._service.search_files(
                    request.text,
                    mode=request.mode,
                    filters=request.filters,
                    page=page,
                    page_size=size,
                )
            else:
                result = self._service.search(
                    request.text,
                    mode=request.mode,
                    filters=request.filters,
                    page=page,
                    page_size=size,
                )
        except QueryError:
            return PageOutcome(page=page, error=ERROR_QUERY)
        except DocSearchError:
            return PageOutcome(page=page, error=ERROR_SEARCH)
        return PageOutcome(page=page, result=result)

    def _first_page_done(
        self, generation: int, request: SearchRequest, outcome: PageOutcome
    ) -> None:
        if generation != self._generation:
            return
        self._busy = False
        result = outcome.result
        if result is None:
            self._fail(outcome.error)
            return
        self._error = None
        self._elapsed = result.elapsed
        self._active = request
        self._shown_grouped = request.grouped
        if isinstance(result, FileSearchResult):
            self._total_hits = result.total_hits
            self._show_first_page(self._files, result.total_files, result.groups)
        else:
            self._total_hits = result.total
            self._show_first_page(self._results, result.total, result.hits)
        self._remember(request)
        self._changed.notify(None)

    @staticmethod
    def _show_first_page(model: ResultModel[Any], total: int, items: Sequence[Any]) -> None:
        generation = model.reset(total)
        model.supply(generation, 1, items)

    def _remember(self, request: SearchRequest) -> None:
        """Record a finished search as recent, off the UI thread (M5-T06)."""
        if self._recent is None:
            return
        recorder = self._recent
        self._runner(lambda: _record(recorder, request), self._recorded)

    def _recorded(self, _result: None) -> None:
        """The recent search is stored: observers (the saved-search panel) may read it now."""
        self._changed.notify(None)

    def _request_page(self, grouped: bool, generation: int, page: int) -> None:
        """Called by a result list when a page is shown but not loaded."""
        model = self._model_for(grouped)
        request = self._active
        if request is None or request.grouped != grouped or generation != model.generation:
            model.release(generation, page)
            return
        self._runner(
            lambda: self._load(request, page),
            lambda outcome: self._page_done(model, generation, outcome),
        )

    def _page_done(self, model: ResultModel[Any], generation: int, outcome: PageOutcome) -> None:
        if generation != model.generation:
            return
        result = outcome.result
        if result is None:
            model.release(generation, outcome.page)
            self._error = outcome.error
            self._changed.notify(None)
            return
        items = result.groups if isinstance(result, FileSearchResult) else result.hits
        model.supply(generation, outcome.page, items)

    def _clear(self) -> None:
        self._busy = False
        self._error = None
        self._elapsed = 0.0
        self._total_hits = 0
        self._active = None
        self._results.reset(0)
        self._files.reset(0)
        self._changed.notify(None)

    def _fail(self, error: str | None) -> None:
        self._error = error
        self._elapsed = 0.0
        self._total_hits = 0
        self._active = None
        self._results.reset(0)
        self._files.reset(0)
        self._changed.notify(None)

    def _mark_pending(self) -> None:
        self._pending = True
        self._changed.notify(None)

    def _read_summary(self) -> Summary:
        """Index figures. Called on the worker thread."""
        if not self._index_exists():
            return Summary(corpus=None, incomplete=None)
        report = self._status.snapshot()
        incomplete = None
        if report.ocr.remaining > 0:
            incomplete = report.files_by_state.get(FileState.OCR_PENDING, 0)
        try:
            corpus = self._service.corpus_counts()
        except DocSearchError:
            return Summary(corpus=None, incomplete=incomplete, error=ERROR_SEARCH)
        return Summary(corpus=corpus, incomplete=incomplete)

    def _apply_summary(self, summary: Summary) -> None:
        self._corpus = summary.corpus
        self._incomplete = summary.incomplete
        if summary.error is not None:
            self._error = summary.error
        self._changed.notify(None)


def _record(recorder: RecentRecorder, request: SearchRequest) -> None:
    """Store the search; a failure is logged by its class name only (never the query)."""
    try:
        recorder.record_recent(request.text, request.mode, request.filters)
    except DocSearchError as exc:
        _LOG.warning("recent search not saved: %s", type(exc).__name__)
