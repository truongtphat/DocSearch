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
from collections.abc import Callable

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.enums import FileState
from docsearch.domain.models import CorpusCounts
from docsearch.gui.i18n import Catalog
from docsearch.gui.i18n.plural import count_key
from docsearch.gui.viewmodels.search_contract import PageOutcome as PageOutcome  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import RecentRecorder as RecentRecorder  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import Runner as Runner  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import SearchBackend as SearchBackend  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import SearchRequest as SearchRequest  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import StatusSource as StatusSource  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_contract import Summary as Summary  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_loading import ERROR_QUERY as ERROR_QUERY  # noqa: PLC0414 - re-export
from docsearch.gui.viewmodels.search_loading import ERROR_SEARCH as ERROR_SEARCH  # noqa: PLC0414 - re-export

BANNER_KEY = "banner.still_reading"
_LOG = logging.getLogger(__name__)


class SummaryMixin:
    """The index figures of the search page: file counts, the OCR banner and its dismissal."""

    _runner: Runner
    _index_exists: Callable[[], bool]

    _banner_dismissed: bool
    _catalog: Catalog
    _changed: Observable[None]
    _corpus: CorpusCounts | None
    _error: str | None
    _incomplete: int | None
    _service: SearchBackend
    _status: StatusSource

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
        return self._catalog.t(count_key(BANNER_KEY, self._incomplete), count=self._incomplete)

    @property
    def banner_dismissed(self) -> bool:
        """True when the user closed the banner; it comes back only after the count went to 0."""
        return self._banner_dismissed

    def dismiss_banner(self) -> None:
        """Hide the "index incomplete" banner until the incomplete count drops to 0 and rises."""
        self._banner_dismissed = True
        self._changed.notify(None)

    def refresh_summary(self) -> None:
        """Read the file counts and the OCR state (off the UI thread); updates the banner."""
        self._runner(self._read_summary, self._apply_summary)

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
        if not summary.incomplete:
            self._banner_dismissed = False
        if summary.error is not None:
            self._error = summary.error
        self._changed.notify(None)
