"""Validation tests for the stored-record domain objects (PageRecord and friends)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, TextSource
from docsearch.domain.models import FailureRecord, PageRecord, RemovedFileRecord

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_page_record_accepts_offset_preserving_pair() -> None:
    page = PageRecord(
        number=1,
        text_original="Đơn giá",
        text_search="Don gia",
        source=TextSource.TEXT,
        ocr_confidence=None,
    )
    assert page.extra_tokens == ""
    assert page.id is None


def test_page_record_rejects_length_change_between_texts() -> None:
    with pytest.raises(ValueError, match="same length"):
        PageRecord(number=1, text_original="Đơn", text_search="Don gia", source=TextSource.TEXT)


def test_page_record_rejects_number_below_one() -> None:
    with pytest.raises(ValueError, match="page number"):
        PageRecord(number=0, text_original="a", text_search="a", source=TextSource.TEXT)


@pytest.mark.parametrize("confidence", [-0.1, 1.5])
def test_page_record_rejects_confidence_outside_unit_range(confidence: float) -> None:
    with pytest.raises(ValueError, match="ocr_confidence"):
        PageRecord(
            number=1,
            text_original="a",
            text_search="a",
            source=TextSource.OCR,
            ocr_confidence=confidence,
        )


def test_removed_file_record_holds_pages_in_order() -> None:
    page = PageRecord(number=1, text_original="a", text_search="a", source=TextSource.TEXT)
    removed = RemovedFileRecord(hash="abc", pages=(page,), removed_at=NOW)
    assert removed.pages == (page,)
    assert removed.id is None


def test_failure_record_defaults() -> None:
    failure = FailureRecord(
        path=Path("D:/Synthetic/broken.pdf"),
        reason=FailureReason.CORRUPT,
        first_seen=NOW,
        last_seen=NOW,
    )
    assert failure.retry_count == 0
    assert failure.detail is None
    assert failure.file_id is None
