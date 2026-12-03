"""Tests for the immutable domain objects and their validation."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, RunKind, TextSource
from docsearch.domain.models import ExtractedPage, FileRecord, RunSummary, SearchHit


def _file_record() -> FileRecord:
    return FileRecord(path=Path("folder") / "report.pdf", size=10, mtime_ns=1, kind=FileKind.PDF)


def _search_hit(snippet: str, highlights: tuple[tuple[int, int], ...]) -> SearchHit:
    return SearchHit(
        file_path=Path("folder") / "report.pdf",
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=2,
        snippet=snippet,
        highlights=highlights,
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def test_models_are_frozen() -> None:
    record = _file_record()
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.size = 99  # type: ignore[misc]  # deliberate: proves the dataclass is frozen

    page = ExtractedPage(number=1, text="abc", source=TextSource.TEXT)
    with pytest.raises(dataclasses.FrozenInstanceError):
        page.text = "other"  # type: ignore[misc]  # deliberate: proves the dataclass is frozen

    hit = _search_hit("abc", ((0, 1),))
    with pytest.raises(dataclasses.FrozenInstanceError):
        hit.score = 2.0  # type: ignore[misc]  # deliberate: proves the dataclass is frozen

    summary = RunSummary(kind=RunKind.MANUAL, started=datetime(2026, 1, 1, tzinfo=UTC))
    with pytest.raises(dataclasses.FrozenInstanceError):
        summary.new = 5  # type: ignore[misc]  # deliberate: proves the dataclass is frozen


def test_extracted_page_validation() -> None:
    with pytest.raises(ValueError):
        ExtractedPage(number=0, text="abc", source=TextSource.TEXT)

    with pytest.raises(ValueError):
        ExtractedPage(number=1, text=None, source=TextSource.TEXT, needs_ocr=False)

    page = ExtractedPage(number=1, text=None, source=TextSource.TEXT, needs_ocr=True)
    assert page.text is None
    assert page.needs_ocr is True


def test_search_hit_highlight_bounds() -> None:
    snippet = "Hóa đơn số 12"  # 13 characters
    with pytest.raises(ValueError):
        _search_hit(snippet, ((0, 14),))
    with pytest.raises(ValueError):
        _search_hit(snippet, ((-1, 3),))
    with pytest.raises(ValueError):
        _search_hit(snippet, ((4, 4),))

    hit = _search_hit(snippet, ((0, 4), (9, 13)))
    assert hit.highlights == ((0, 4), (9, 13))


def test_file_record_hashable() -> None:
    first = _file_record()
    second = dataclasses.replace(first, id=7)
    files = {first, second, _file_record()}
    assert len(files) == 2
