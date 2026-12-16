"""Excel export of search results (M5-T05): rows, paging, overwrite, cleanup, formula safety.

The search is a fake that serves ``total`` hits in pages and records every call. Paths are
fictional and nothing here opens a real document.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import DEFAULT_MATCH, Period, SortOrder
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.export import (
    HEADERS,
    ExportError,
    ExportService,
    TargetExistsError,
    cell_text,
)
from docsearch.services.search import SearchResult

FOLDER = Path("Contracts") / "Phong ban"
MODIFIED = datetime(2026, 3, 14, 9, 26)


def _hit(number: int, snippet: str = "Total amount 500 units") -> SearchHit:
    return SearchHit(
        file_path=FOLDER / f"file-{number}.pdf",
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=number,
        snippet=snippet,
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


@dataclass
class FakeHits:
    """Serves ``total`` hits in pages; records each call. ``fail_on_page`` raises instead."""

    total: int
    snippet: str = "Total amount 500 units"
    fail_on_page: int | None = None
    calls: list[int] = field(default_factory=list)

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        self.calls.append(page)
        if page == self.fail_on_page:
            raise DocSearchError("the search failed in the middle")
        first = (page - 1) * page_size
        count = max(0, min(page_size, self.total - first))
        hits = tuple(_hit(first + offset + 1, self.snippet) for offset in range(count))
        return SearchResult(
            hits=hits, total=self.total, page=page, page_size=page_size, elapsed=0.0
        )


def _modified(_path: Path) -> datetime | None:
    return MODIFIED


def _read_rows(path: Path) -> list[tuple[object, ...]]:
    workbook = load_workbook(path, read_only=True)
    try:
        sheet = workbook.active
        assert sheet is not None
        return [tuple(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _service(fake: FakeHits) -> ExportService:
    return ExportService(fake, modified_of=_modified)


def test_1200_hits_give_1200_rows_and_a_header(tmp_path: Path) -> None:
    target = tmp_path / "docsearch-results.xlsx"
    fake = FakeHits(total=1200)

    written = _service(fake).export_xlsx("tong", target)

    assert written == 1200
    rows = _read_rows(target)
    assert rows[0] == HEADERS
    assert len(rows) == 1201
    assert rows[1] == (
        "file-1.pdf",
        str(FOLDER),
        "page 1",
        "Total amount 500 units",
        MODIFIED,
    )
    assert fake.calls == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]


@pytest.mark.slow
def test_export_pages_through_a_100k_result_set(tmp_path: Path) -> None:
    fake = FakeHits(total=100_000, snippet="x")

    written = _service(fake).export_xlsx("tong", tmp_path / "big.xlsx")

    assert written == 100_000
    assert len(fake.calls) == 100_000 // MAX_PAGE_SIZE
    assert fake.calls == list(range(1, 100_000 // MAX_PAGE_SIZE + 1))


def test_limit_stops_the_export_early(tmp_path: Path) -> None:
    fake = FakeHits(total=1200)

    written = _service(fake).export_xlsx("tong", tmp_path / "few.xlsx", limit=150)

    assert written == 150
    assert len(_read_rows(tmp_path / "few.xlsx")) == 151
    assert fake.calls == [1, 2]


def test_existing_target_is_not_overwritten_by_default(tmp_path: Path) -> None:
    target = tmp_path / "docsearch-results.xlsx"
    target.write_bytes(b"keep me")

    with pytest.raises(TargetExistsError):
        _service(FakeHits(total=3)).export_xlsx("tong", target)

    assert target.read_bytes() == b"keep me"
    assert not (tmp_path / "docsearch-results.xlsx.tmp").exists()


def test_existing_target_is_replaced_when_overwrite_is_asked(tmp_path: Path) -> None:
    target = tmp_path / "docsearch-results.xlsx"
    target.write_bytes(b"old")

    written = _service(FakeHits(total=2)).export_xlsx("tong", target, overwrite=True)

    assert written == 2
    assert len(_read_rows(target)) == 3


def test_temp_file_is_removed_when_the_search_fails(tmp_path: Path) -> None:
    target = tmp_path / "failed.xlsx"
    fake = FakeHits(total=1200, fail_on_page=3)

    with pytest.raises(DocSearchError):
        _service(fake).export_xlsx("tong", target)

    assert not target.exists()
    assert list(tmp_path.iterdir()) == []


def test_unwritable_target_raises_export_error_and_leaves_no_temp(tmp_path: Path) -> None:
    target = tmp_path / "missing-folder" / "out.xlsx"

    with pytest.raises(ExportError):
        _service(FakeHits(total=1)).export_xlsx("tong", target)

    assert list(tmp_path.iterdir()) == []


def test_formula_like_cells_get_an_apostrophe(tmp_path: Path) -> None:
    target = tmp_path / "formulas.xlsx"
    snippets = ('=HYPERLINK("x")', "+1-2", "-3", "@SUM(A1)")
    service = ExportService(_Sequence(snippets), modified_of=_modified)

    service.export_xlsx("tong", target)

    values = [row[3] for row in _read_rows(target)[1:]]
    assert values == [f"'{snippet}" for snippet in snippets]


def test_cell_text_prefixes_only_formula_starters() -> None:
    assert cell_text("=1+1") == "'=1+1"
    assert cell_text("+5") == "'+5"
    assert cell_text("-5") == "'-5"
    assert cell_text("@cmd") == "'@cmd"
    assert cell_text("Hop dong =) 5") == "Hop dong =) 5"


def test_illegal_control_characters_are_replaced(tmp_path: Path) -> None:
    target = tmp_path / "control.xlsx"
    service = ExportService(_Sequence(("Dong\x00mot\x07hai",)), modified_of=_modified)

    service.export_xlsx("tong", target)

    assert _read_rows(target)[1][3] == "Dong mot hai"


def test_unknown_modification_time_leaves_the_cell_empty(tmp_path: Path) -> None:
    target = tmp_path / "no-time.xlsx"
    service = ExportService(FakeHits(total=1), modified_of=lambda _path: None)

    service.export_xlsx("tong", target)

    row = _read_rows(target)[1]
    assert (*row, None)[4] is None


class _Sequence:
    """Serves one hit per snippet, in order, from a fixed tuple of snippets."""

    def __init__(self, snippets: tuple[str, ...]) -> None:
        self._snippets = snippets

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        first = (page - 1) * page_size
        chosen = self._snippets[first : first + page_size]
        hits = tuple(_hit(first + offset + 1, snippet) for offset, snippet in enumerate(chosen))
        return SearchResult(
            hits=hits, total=len(self._snippets), page=page, page_size=page_size, elapsed=0.0
        )


@dataclass
class OptionsHits:
    """Records the search options of every call; serves one hit (M11-T07)."""

    calls: list[dict[str, object]] = field(default_factory=list)

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        self.calls.append({"match": match, "sort": sort, "period": period})
        return SearchResult(hits=(_hit(1),), total=1, page=page, page_size=page_size, elapsed=0.0)


def test_export_passes_match_sort_and_period_to_the_search(tmp_path: Path) -> None:
    fake = OptionsHits()
    written = _service(fake).export_xlsx(
        "tong",
        tmp_path / "options.xlsx",
        match=MatchType.ANY,
        sort=SortOrder.NEWEST,
        period=Period.THIS_YEAR,
    )
    assert written == 1
    assert fake.calls == [
        {"match": MatchType.ANY, "sort": SortOrder.NEWEST, "period": Period.THIS_YEAR}
    ]


def test_export_default_call_passes_the_default_options(tmp_path: Path) -> None:
    fake = OptionsHits()
    _service(fake).export_xlsx("tong", tmp_path / "defaults.xlsx")
    assert fake.calls == [{"match": DEFAULT_MATCH, "sort": SortOrder.RELEVANCE, "period": None}]
