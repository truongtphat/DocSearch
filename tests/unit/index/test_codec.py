"""Tests for the index column codecs: UTC timestamps and the removed-file page blob."""

from __future__ import annotations

import zlib
from datetime import UTC, datetime, timedelta, timezone

import pytest

from docsearch.domain.enums import TextSource
from docsearch.domain.models import PageRecord
from docsearch.index.codec import decode_pages, encode_pages, from_db_time, to_db_time
from docsearch.index.db import IndexDatabaseError


def test_to_db_time_is_utc_with_fixed_microseconds() -> None:
    whole = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert to_db_time(whole) == "2026-01-02T03:04:05.000000+00:00"


def test_to_db_time_converts_other_offsets_to_utc() -> None:
    local = datetime(2026, 1, 2, 10, 0, 0, 500, tzinfo=timezone(timedelta(hours=7)))
    assert to_db_time(local) == "2026-01-02T03:00:00.000500+00:00"


def test_db_time_text_sorts_in_time_order() -> None:
    earlier = datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)
    later = earlier + timedelta(microseconds=1)
    assert to_db_time(earlier) < to_db_time(later)
    assert to_db_time(earlier) < to_db_time(earlier + timedelta(seconds=1))


def test_db_time_round_trips() -> None:
    value = datetime(2026, 5, 6, 7, 8, 9, 10, tzinfo=UTC)
    assert from_db_time(to_db_time(value)) == value


def test_to_db_time_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        to_db_time(datetime(2026, 1, 1))


def test_page_blob_round_trips_accents_and_ocr_confidence() -> None:
    pages = (
        PageRecord(
            number=1,
            text_original="Hợp đồng số 12/2024",
            text_search="Hop dong so 12/2024",
            source=TextSource.TEXT,
            extra_tokens="d20240315",
        ),
        PageRecord(
            number=2,
            text_original="Đơn giá 1.500.000 đ",
            text_search="Don gia 1.500.000 d",
            source=TextSource.OCR,
            ocr_confidence=0.75,
        ),
    )
    assert decode_pages(encode_pages(pages)) == pages


def test_page_blob_is_compressed() -> None:
    text = "Tổng cộng 1.500.000 đồng. " * 200
    page = PageRecord(number=1, text_original=text, text_search=text, source=TextSource.TEXT)
    blob = encode_pages([page])
    assert len(blob) < len(text.encode("utf-8")) // 4


def test_empty_page_list_round_trips() -> None:
    assert decode_pages(encode_pages([])) == ()


def test_damaged_blob_raises_index_error() -> None:
    with pytest.raises(IndexDatabaseError):
        decode_pages(b"not zlib at all")


def test_blob_with_unknown_source_raises_index_error() -> None:
    raw = '[{"n":1,"o":"a","s":"a","x":"","src":"carrier-pigeon","c":null}]'
    with pytest.raises(IndexDatabaseError):
        decode_pages(zlib.compress(raw.encode("utf-8")))


def test_blob_with_invalid_page_raises_index_error() -> None:
    raw = '[{"n":0,"o":"a","s":"a","x":"","src":"text","c":null}]'
    with pytest.raises(IndexDatabaseError):
        decode_pages(zlib.compress(raw.encode("utf-8")))
