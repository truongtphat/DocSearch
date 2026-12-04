"""Tests for OCR confidence buckets, the 0-1 / 0-100 conversion and the CLI label."""

from __future__ import annotations

import math

import pytest

from docsearch.config.settings import ConfidenceSettings
from docsearch.ocr.confidence import ConfidenceBucket, bucket, ocr_label, to_unit

DEFAULTS = ConfidenceSettings()


@pytest.mark.parametrize(
    ("confidence", "expected"),
    [
        (100.0, ConfidenceBucket.GOOD),
        (85.0, ConfidenceBucket.GOOD),  # exactly good_min
        (84.99, ConfidenceBucket.FAIR),
        (65.0, ConfidenceBucket.FAIR),  # exactly fair_min
        (64.99, ConfidenceBucket.BLURRY),
        (0.0, ConfidenceBucket.BLURRY),
    ],
)
def test_bucket_boundaries_with_default_thresholds(
    confidence: float, expected: ConfidenceBucket
) -> None:
    assert bucket(confidence, DEFAULTS) is expected


def test_none_is_a_text_page_and_gives_none() -> None:
    assert bucket(None, DEFAULTS) is None


@pytest.mark.parametrize("confidence", [-1.0, 100.5, 101.0, math.nan])
def test_bucket_rejects_values_outside_0_100(confidence: float) -> None:
    with pytest.raises(ValueError):
        bucket(confidence, DEFAULTS)


def test_bucket_uses_the_thresholds_it_is_given() -> None:
    strict = ConfidenceSettings(good_min=95.0, fair_min=90.0)

    assert bucket(91.0, strict) is ConfidenceBucket.FAIR
    assert bucket(85.0, strict) is ConfidenceBucket.BLURRY
    assert bucket(85.0, DEFAULTS) is ConfidenceBucket.GOOD


def test_bucket_values_are_the_plain_words() -> None:
    assert [item.value for item in ConfidenceBucket] == ["good", "fair", "blurry"]


@pytest.mark.parametrize(
    ("confidence_0_100", "expected"),
    [(0.0, 0.0), (91.0, 0.91), (100.0, 1.0), (12.5, 0.125)],
)
def test_to_unit_converts_0_100_to_0_1(confidence_0_100: float, expected: float) -> None:
    assert to_unit(confidence_0_100) == pytest.approx(expected)


@pytest.mark.parametrize("confidence_0_100", [-0.1, 100.1, math.nan])
def test_to_unit_rejects_values_outside_0_100(confidence_0_100: float) -> None:
    with pytest.raises(ValueError):
        to_unit(confidence_0_100)


def test_bucket_and_to_unit_agree_on_the_scale() -> None:
    # The same engine value, read on both scales, gives the same bucket.
    assert bucket(to_unit(91.0) * 100, DEFAULTS) is ConfidenceBucket.GOOD


@pytest.mark.parametrize(
    ("stored", "label"),
    [
        (0.91, "[OCR 91%]"),
        (1.0, "[OCR 100%]"),
        (0.0, "[OCR 0%]"),
        (0.915, "[OCR 92%]"),  # half rounds up, not to even
        (0.845, "[OCR 85%]"),
        (0.5, "[OCR 50%]"),
    ],
)
def test_ocr_label_takes_the_stored_unit_scale(stored: float, label: str) -> None:
    assert ocr_label(stored) == label


def test_ocr_label_is_empty_for_text_pages() -> None:
    assert ocr_label(None) == ""


@pytest.mark.parametrize("stored", [-0.01, 1.01, math.nan])
def test_ocr_label_rejects_values_outside_0_1(stored: float) -> None:
    with pytest.raises(ValueError):
        ocr_label(stored)


def test_ocr_label_does_not_take_the_0_100_scale() -> None:
    # 91 on the engine scale is out of range for the stored scale: a clear error, not "[OCR 9100%]".
    with pytest.raises(ValueError):
        ocr_label(91.0)
