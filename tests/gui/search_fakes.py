"""Fakes shared by the search window tests (M5-T03): a search service, a status source, runners.

Paths are fictional (``Contracts/file-N.pdf``). Nothing here reads the index or a document.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import CorpusCounts, FileGroup, SearchHit
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.search import FileSearchResult, SearchResult

FICTIONAL_FOLDER = Path("Contracts")


@dataclass(frozen=True, slots=True)
class SearchCall:
    """One call the view model made to the service."""

    text: str
    mode: SearchMode
    filters: FilterSpec | None
    page: int
    page_size: int
    match: MatchType = MatchType.ALL
    sort: SortOrder = SortOrder.RELEVANCE
    period: Period | None = None


def make_hit(number: int, *, needs_ocr: bool = False) -> SearchHit:
    """A hit on page ``number`` of a fictional file."""
    return SearchHit(
        file_path=FICTIONAL_FOLDER / f"file-{number}.pdf",
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=number,
        snippet="Total amount 500 units",
        highlights=((6, 12),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
        needs_ocr=needs_ocr,
    )


def make_browse_hit(number: int) -> SearchHit:
    """A browsed file (M11-T13): unit 1, no snippet, a fixed modified time."""
    return SearchHit(
        file_path=FICTIONAL_FOLDER / f"browse-{number}.pdf",
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=1,
        snippet="",
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=0.0,
        file_mtime_ns=FICTIONAL_MTIME_NS,
    )


FICTIONAL_MTIME_NS = 1_700_000_000_000_000_000


def make_group(number: int, *, needs_ocr: bool = False) -> FileGroup:
    """A file group of one hit: the fictional file of :func:`make_hit` with ``number``."""
    hit = make_hit(number, needs_ocr=needs_ocr)
    return FileGroup(
        file_path=hit.file_path,
        kind=hit.kind,
        needs_ocr=needs_ocr,
        hit_count=1,
        units=(number,),
        best=hit,
        hits=(hit,),
        score=hit.score,
    )


class FakeSearchService:
    """Serves ``total`` hits (or files) in pages and records every call. ``error`` is raised.

    ``calls`` holds the ungrouped searches, ``file_calls`` the grouped ones (M8-T12).
    """

    def __init__(
        self,
        total: int = 3,
        *,
        error: Exception | None = None,
        needs_ocr: bool = False,
        browse_total: int = 0,
    ) -> None:
        self.total = total
        self.error = error
        self.needs_ocr = needs_ocr
        self.browse_total = browse_total
        self.calls: list[SearchCall] = []
        self.file_calls: list[SearchCall] = []
        self.browse_calls: list[SearchCall] = []

    def is_browse(
        self,
        text: str,
        *,
        filters: FilterSpec | None = None,
        period: Period | None = None,
    ) -> bool:
        """True for a text that starts with ``type:`` (the tests' inline-filter query)."""
        return text.startswith("type:")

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
        """One page of ``browse_total`` browsed files; records the call (with its sort)."""
        self.browse_calls.append(
            SearchCall(text, SearchMode.NORMAL, filters, page, page_size, sort=sort, period=period)
        )
        if self.error is not None:
            raise self.error
        first = (page - 1) * page_size
        count = max(0, min(page_size, self.browse_total - first))
        hits = tuple(make_browse_hit(first + offset + 1) for offset in range(count))
        return SearchResult(
            hits=hits, total=self.browse_total, page=page, page_size=page_size, elapsed=0.01
        )

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        """One page of the fake result; records the call first."""
        self.calls.append(SearchCall(text, mode, filters, page, page_size, match, sort, period))
        if self.error is not None:
            raise self.error
        first = (page - 1) * page_size
        count = max(0, min(page_size, self.total - first))
        hits = tuple(
            make_hit(first + offset + 1, needs_ocr=self.needs_ocr) for offset in range(count)
        )
        return SearchResult(
            hits=hits, total=self.total, page=page, page_size=page_size, elapsed=0.02
        )

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> FileSearchResult:
        """One page of file groups, one hit each; records the call first."""
        self.file_calls.append(
            SearchCall(text, mode, filters, page, page_size, match, sort, period)
        )
        if self.error is not None:
            raise self.error
        first = (page - 1) * page_size
        count = max(0, min(page_size, self.total - first))
        groups = tuple(
            make_group(first + offset + 1, needs_ocr=self.needs_ocr) for offset in range(count)
        )
        return FileSearchResult(
            groups=groups,
            total_files=self.total,
            total_hits=self.total,
            page=page,
            page_size=page_size,
            elapsed=0.02,
        )

    def corpus_counts(self) -> CorpusCounts:
        """Fixed counts: five files, fifty pages."""
        return CorpusCounts(files=5, pages=50)


class FakeStatusSource:
    """Returns the report it was given."""

    def __init__(self, report: StatusReport | None = None) -> None:
        self.report = StatusReport(indexed=True) if report is None else report

    def snapshot(self) -> StatusReport:
        """The fixed report."""
        return self.report


def incomplete_report(pending_files: int = 2) -> StatusReport:
    """An index where OCR still has pages left, in ``pending_files`` files."""
    return StatusReport(
        indexed=True,
        files_by_state={FileState.OCR_PENDING: pending_files},
        ocr=OcrProgress(total=10, done=3),
    )


def sync_runner[T](work: Callable[[], T], done: Callable[[T], None]) -> None:
    """Runs the work at once, on this thread."""
    done(work())


class DeferredRunner:
    """Keeps every job until the test runs it, so the order of results can be chosen."""

    def __init__(self) -> None:
        self.jobs: list[tuple[Callable[[], Any], Callable[[Any], None]]] = []

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Queue the job."""
        self.jobs.append((work, done))

    def run_at(self, index: int) -> None:
        """Run the queued job at ``index`` and deliver its result."""
        work, done = self.jobs.pop(index)
        done(work())


def english_catalog() -> Catalog:
    """The catalog in English, as the tests expect the texts."""
    catalog = load_catalog()
    catalog.set_language("en")
    return catalog
