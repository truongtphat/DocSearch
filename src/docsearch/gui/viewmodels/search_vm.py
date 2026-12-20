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
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileKind
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_explain import SearchExplanation
from docsearch.domain.search_spec import Period, SortOrder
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
from docsearch.gui.viewmodels.search_options import (
    OptionsState,
    mode_for_match,
)
from docsearch.gui.viewmodels.search_read import SearchReadMixin
from docsearch.gui.viewmodels.search_run import SearchRunMixin
from docsearch.gui.viewmodels.search_summary import SummaryMixin
from docsearch.gui.viewmodels.type_counts import TypeCounts
from docsearch.search.query import MatchType, SearchMode
from docsearch.services.search import period_bounds

_LOG = logging.getLogger(__name__)


class SearchViewModel(SearchReadMixin, SummaryMixin, SearchRunMixin):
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
        counts_enabled: bool = False,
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
        self._counts_enabled = counts_enabled
        self._explanation: SearchExplanation | None = None
        self._type_counts: TypeCounts | None = None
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
        self._banner_dismissed = False
        self._changed: Observable[None] = Observable()

    @property
    def current_request(self) -> SearchRequest:
        """The search the controls describe now (text, mode, filters), shown or not."""
        return self._current_request()

    @property
    def total(self) -> int:
        """Rows of the last successful search: files when grouped, hits otherwise."""
        return self._shown_model().total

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
