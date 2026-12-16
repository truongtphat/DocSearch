"""View model of the search window (M5-T03). No Qt: views draw its state.

Searches run through an injected ``runner``: ``runner(work, done)`` calls ``work`` (off the UI
thread in the app, synchronously in tests) and then ``done(result)`` on the UI thread. Every
search gets a generation number; a result that arrives after a newer search started is dropped.
An empty query clears the list, unless a filter is set: then it lists the matching files, a
browse (M11-T13). Search errors become catalog keys (``error``), never exceptions.
The index is never created here: when no index file exists, nothing is searched.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_spec import Period, SearchOptions, SortOrder
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.result_model import ResultModel
from docsearch.gui.viewmodels.search_contract import PageOutcome as PageOutcome  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import RecentRecorder as RecentRecorder  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import Runner as Runner  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import SearchBackend as SearchBackend  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import SearchRequest as SearchRequest  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import StatusSource as StatusSource  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import Summary as Summary  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_loading import ERROR_QUERY as ERROR_QUERY  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_loading import ERROR_SEARCH as ERROR_SEARCH  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_loading import load_page
from docsearch.gui.viewmodels.search_options import (
    Disabled,
    OptionsState,
    changed_count,
    filtered_line,
    mode_for_match,
)
from docsearch.gui.viewmodels.search_options import disabled as disabled_controls
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.search import FILE_TYPES, FileSearchResult, build_filters, period_bounds

BANNER_KEY = "banner.still_reading"
_LOG = logging.getLogger(__name__)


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
        today: Callable[[], date] = date.today,
    ) -> None:
        self._service = service
        self._status = status
        self._index_exists = index_exists
        self._catalog = catalog
        self._runner = runner
        self._recent = recent
        self._remember_grouped = remember_grouped
        self._today = today
        self._grouped = grouped
        self._shown_grouped = False
        self._query = ""
        self._options = OptionsState()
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
        return self._options.mode

    @property
    def fuzzy(self) -> bool:
        """True when small spelling differences are allowed (the fuzzy mode)."""
        return self._options.mode is SearchMode.FUZZY

    @property
    def match(self) -> MatchType:
        """How the words of the query combine."""
        return self._options.match

    @property
    def sort(self) -> SortOrder:
        """Order of the results (relevance, newest or oldest first)."""
        return self._options.sort

    @property
    def period(self) -> Period | None:
        """The quick period that set the dates, or ``None`` when they were set by hand."""
        return self._options.period

    @property
    def options_state(self) -> OptionsState:
        """The search options as one value (match, mode, dates, types, folder, sort)."""
        return self._options

    @property
    def options_count(self) -> int:
        """How many options differ from the defaults: the badge of the Advanced panel."""
        return changed_count(self.options_state)

    @property
    def filtered_text(self) -> str | None:
        """The "Filtered: ..." line, or ``None`` when every option is the default."""
        return filtered_line(self.options_state, self._catalog.t)

    @property
    def disabled(self) -> Disabled:
        """The controls that are not allowed now, with the tooltip key of each."""
        return disabled_controls(self.options_state)

    @property
    def types(self) -> frozenset[FileKind]:
        """File kinds to search; empty means every kind."""
        return self._options.kinds

    @property
    def folder(self) -> Path | None:
        """Folder to search in, including its subfolders; ``None`` means every folder."""
        return self._options.folder

    @property
    def date_from(self) -> date | None:
        """First modified day to include, or ``None``."""
        return self._options.date_from

    @property
    def date_to(self) -> date | None:
        """Last modified day to include, or ``None``."""
        return self._options.date_to

    @property
    def grouped(self) -> bool:
        """True when the next search groups the hits by file (the "Group by file" box)."""
        return self._grouped

    @property
    def showing_groups(self) -> bool:
        """True when the shown results are file groups (the last successful search grouped)."""
        return self._shown_grouped

    @property
    def showing_browse(self) -> bool:
        """True when the shown results came from a browse: files listed by their filters."""
        return self._active is not None and self._active.browse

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
        self._update(mode=mode)

    def set_fuzzy(self, enabled: bool) -> None:
        """Allow or refuse small spelling differences. Choosing it switches the match to *All words*
        (D-093); turning it off from fuzzy gives normal and keeps the match."""
        if enabled:
            self._update(mode=SearchMode.FUZZY, match=MatchType.ALL)
        elif self._options.mode is SearchMode.FUZZY:
            self.set_mode(SearchMode.NORMAL)

    def set_accents(self, enabled: bool) -> None:
        """Require the accents to match (exact mode). Turning it off from exact gives normal."""
        if enabled:
            self.set_mode(SearchMode.EXACT)
        elif self._options.mode is SearchMode.EXACT:
            self.set_mode(SearchMode.NORMAL)

    def set_match(self, match: MatchType) -> None:
        """Choose how the words combine. A mode that the match type forbids gives way first."""
        self._update(match=match, mode=mode_for_match(self._options.mode, match))

    def set_sort(self, sort: SortOrder) -> None:
        """Choose the order of the results; the search runs when :meth:`run` is called."""
        self._update(sort=sort)

    def set_period(self, period: Period | None) -> None:
        """Use a quick period: From and To become its days. ``None`` clears it and both dates."""
        first, last = (None, None) if period is None else period_bounds(period, self._today())
        self._update(period=period, date_from=first, date_to=last)

    def reset_all(self) -> None:
        """Back to the defaults; the query and the grouping stay. No search runs here."""
        self._options = OptionsState()
        self._mark_pending()

    def set_types(self, kinds: Iterable[FileKind]) -> None:
        """Choose the file kinds to search; an empty selection searches every kind."""
        self._update(kinds=frozenset(kinds))

    def set_folder(self, folder: Path | None) -> None:
        """Limit the search to ``folder`` and below; ``None`` searches every folder."""
        self._update(folder=folder)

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
        """Limit the search to files modified between the two days (inclusive); ``None`` = open.
        Typed dates replace a quick period, so the period is cleared."""
        self._update(date_from=date_from, date_to=date_to, period=None)

    def _update(self, **changes: Any) -> None:
        """Replace some of the search options, then mark the search as pending."""
        self._options = replace(self._options, **changes)
        self._mark_pending()

    # --- searching -------------------------------------------------------------------------
    def run(self) -> None:
        """Start a search with the current query and filters. Superseded searches are dropped."""
        self._generation += 1
        self._pending = False
        if not self._index_exists() or not (self._query.strip() or self._has_filter()):
            self._clear()
            return
        generation = self._generation
        request = self._request_to_run()
        self._busy = True
        self._error = None
        self._changed.notify(None)
        self._runner(
            lambda: load_page(self._service, request, 1, self._page_size(request), first=True),
            lambda outcome: self._first_page_done(generation, request, outcome),
        )

    def _request_to_run(self) -> SearchRequest:
        """The search for :meth:`run`: a browse when the query is blank (M11-T13)."""
        if self._query.strip():
            return self._current_request()
        return replace(self._current_request(), grouped=False, browse=True)

    def _has_filter(self) -> bool:
        """True when any option narrows the files: a type, a folder, dates or a period."""
        options = self._options
        return bool(
            options.kinds
            or options.folder is not None
            or options.date_from is not None
            or options.date_to is not None
            or options.period is not None
        )

    def _page_size(self, request: SearchRequest) -> int:
        return self._model_for(request.grouped).page_size

    def refresh_summary(self) -> None:
        """Read the file counts and the OCR state (off the UI thread); updates the banner."""
        self._runner(self._read_summary, self._apply_summary)

    def _current_request(self) -> SearchRequest:
        return SearchRequest(
            text=self._query,
            mode=self._options.mode,
            filters=self._filters(),
            grouped=self._grouped,
            options=SearchOptions(
                match=self._options.match, sort=self._options.sort, period=self._options.period
            ),
        )

    def _shown_model(self) -> ResultModel[Any]:
        return self._files if self._shown_grouped else self._results

    def _model_for(self, grouped: bool) -> ResultModel[Any]:
        return self._files if grouped else self._results

    def _filters(self) -> FilterSpec | None:
        kinds = tuple(kind for kind in FILE_TYPES if FileKind(kind) in self._options.kinds)
        folder = None if self._options.folder is None else str(self._options.folder)
        return build_filters(
            folder=folder,
            kinds=kinds,
            modified_from=self._options.date_from,
            modified_to=self._options.date_to,
        )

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
        shown = replace(request, grouped=False, browse=True) if outcome.browse else request
        self._active = shown
        self._shown_grouped = shown.grouped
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
        if self._recent is None or not request.text.strip():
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
            lambda: load_page(self._service, request, page, model.page_size, first=False),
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
        recorder.record_recent(
            request.text,
            request.mode,
            request.filters,
            request.options,
        )
    except DocSearchError as exc:
        _LOG.warning("recent search not saved: %s", type(exc).__name__)
