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
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_explain import SearchExplanation
from docsearch.domain.search_spec import SearchOptions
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
    OptionsState,
    has_filter,
)
from docsearch.gui.viewmodels.type_counts import TypeCounts, count_types
from docsearch.search.query import FilterSpec
from docsearch.services.search import FileSearchResult, build_filters

BANNER_KEY = "banner.still_reading"
_LOG = logging.getLogger(__name__)


class SearchRunMixin:
    """Runs a search, shows its pages and remembers it (the paging and busy state)."""

    _runner: Runner
    _index_exists: Callable[[], bool]
    _today: Callable[[], date]
    _remember_grouped: Callable[[bool], None] | None

    _active: SearchRequest | None
    _busy: bool
    _changed: Observable[None]
    _counts_enabled: bool
    _elapsed: float
    _error: str | None
    _explanation: SearchExplanation | None
    _files: ResultModel[FileGroup]
    _generation: int
    _grouped: bool
    _options: OptionsState
    _pending: bool
    _query: str
    _recent: RecentRecorder | None
    _results: ResultModel[SearchHit]
    _service: SearchBackend
    _shown_grouped: bool
    _total_hits: int
    _type_counts: TypeCounts | None

    def run(self) -> None:
        """Start a search with the current query and filters. Superseded searches are dropped."""
        self._generation += 1
        self._pending = False
        if not self._index_exists() or not (self._query.strip() or self._has_filter()):
            self._clear()
            return
        generation = self._generation
        request = self._request_to_run()
        size = self._page_size(request)
        self._busy = True
        self._error = None
        self._changed.notify(None)
        self._runner(
            lambda: self._first_job(request, size),
            lambda first: self._first_page_done(generation, request, first),
        )

    def _first_job(self, request: SearchRequest, size: int) -> _FirstPage:
        """Runs on the worker: the first page and, when wanted, its counts per type (M14-T08).

        One job, so the counts are never a second hop after the page; a browse has no counts.
        """
        outcome = load_page(self._service, request, 1, size, first=True)
        counted = self._counts_enabled and outcome.result is not None and not outcome.browse
        counts = count_types(self._service, request) if counted and request.text.strip() else None
        return _FirstPage(outcome, counts)

    def _request_to_run(self) -> SearchRequest:
        """The search for :meth:`run`: a browse when the query is blank (M11-T13)."""
        if self._query.strip():
            return self._current_request()
        return replace(self._current_request(), grouped=False, browse=True)

    def _has_filter(self) -> bool:
        """True when any option narrows the files: a type, a folder, dates or a period."""
        options = self._options
        return has_filter(options)

    def _page_size(self, request: SearchRequest) -> int:
        return self._model_for(request.grouped).page_size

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
        kinds = tuple(kind.value for kind in FileKind if kind in self._options.kinds)
        folder = None if self._options.folder is None else str(self._options.folder)
        return build_filters(
            folder=folder,
            kinds=kinds,
            modified_from=self._options.date_from,
            modified_to=self._options.date_to,
        )

    def _first_page_done(self, generation: int, request: SearchRequest, first: _FirstPage) -> None:
        if generation != self._generation:
            return
        self._busy = False
        outcome = first.outcome
        result = outcome.result
        if result is None:
            self._fail(outcome.error)
            return
        self._error = None
        self._elapsed = result.elapsed
        shown = replace(request, grouped=False, browse=True) if outcome.browse else request
        self._active = shown
        self._shown_grouped = shown.grouped
        self._explanation = result.explanation
        self._type_counts = first.counts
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
        self._explanation = None
        self._type_counts = None
        self._results.reset(0)
        self._files.reset(0)
        self._changed.notify(None)

    def _fail(self, error: str | None) -> None:
        self._error = error
        self._elapsed = 0.0
        self._total_hits = 0
        self._active = None
        self._explanation = None
        self._type_counts = None
        self._results.reset(0)
        self._files.reset(0)
        self._changed.notify(None)

    def _mark_pending(self) -> None:
        self._pending = True
        self._changed.notify(None)


@dataclass(frozen=True, slots=True)
class _FirstPage:
    """What the first-page job returns: the page outcome and the per-type counts (or None)."""

    outcome: PageOutcome
    counts: TypeCounts | None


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
