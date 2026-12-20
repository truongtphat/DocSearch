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
from datetime import date
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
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
    Disabled,
    OptionsState,
    changed_count,
    filtered_line,
    has_filter,
)
from docsearch.gui.viewmodels.search_options import disabled as disabled_controls
from docsearch.gui.viewmodels.type_counts import TypeCounts
from docsearch.search.query import MatchType, SearchMode

BANNER_KEY = "banner.still_reading"
_LOG = logging.getLogger(__name__)


class SearchReadMixin:
    """Read-only state of the search page: the query, the options and the results."""

    _active: SearchRequest | None
    _busy: bool
    _catalog: Catalog
    _elapsed: float
    _error: str | None
    _files: ResultModel[FileGroup]
    _grouped: bool
    _options: OptionsState
    _pending: bool
    _query: str
    _results: ResultModel[SearchHit]
    _shown_grouped: bool
    _total_hits: int
    _explanation: SearchExplanation | None
    _type_counts: TypeCounts | None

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
    def total_hits(self) -> int:
        """Matching pages of the last successful search, grouped or not."""
        return self._total_hits

    @property
    def elapsed(self) -> float:
        """Seconds the last successful search took."""
        return self._elapsed

    @property
    def explanation(self) -> SearchExplanation | None:
        """What the shown search looked for (M14-T07); ``None`` for a browse or no search."""
        return self._explanation

    @property
    def type_counts(self) -> TypeCounts | None:
        """Files with a match per type for the shown search; ``None`` until counted (or none)."""
        return self._type_counts

    @property
    def filtered(self) -> bool:
        """True when a type, folder, date or period narrows the files (a browse with no words)."""
        return has_filter(self._options)
