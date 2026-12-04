"""OCR confidence buckets (good / fair / blurry) and the ``[OCR 91%]`` label. Pure functions.

Two scales meet here, and every function says which one it takes:

* **0-100**: what engines report (``OcrResult.mean_confidence``) and what the thresholds in
  ``ConfidenceSettings`` use. ``bucket()`` takes this scale.
* **0-1**: what the index stores (``PageRecord.ocr_confidence``, ``SearchHit.ocr_confidence``).
  ``ocr_label()`` takes this scale. ``to_unit()`` converts 0-100 to 0-1.

Thresholds are provisional until the OCR accuracy set B (M3-T05) confirms them.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from docsearch.config.settings import ConfidenceSettings

SCALE_MAX = 100.0


class ConfidenceBucket(StrEnum):
    """How readable an OCR page is, from its mean word confidence."""

    GOOD = "good"
    FAIR = "fair"
    BLURRY = "blurry"


def bucket(confidence: float | None, thresholds: ConfidenceSettings) -> ConfidenceBucket | None:
    """Bucket a mean word confidence on the 0-100 scale.

    ``>= good_min`` is GOOD, ``>= fair_min`` is FAIR, anything lower is BLURRY. ``None`` (a page
    read from its text layer, not by OCR) gives ``None``. Raises ``ValueError`` outside 0-100.
    """
    if confidence is None:
        return None
    _check_range(confidence, SCALE_MAX, "confidence")
    if confidence >= thresholds.good_min:
        return ConfidenceBucket.GOOD
    if confidence >= thresholds.fair_min:
        return ConfidenceBucket.FAIR
    return ConfidenceBucket.BLURRY


def to_unit(conf_0_100: float) -> float:
    """Convert a 0-100 confidence to the stored 0-1 scale. Raises ``ValueError`` outside 0-100."""
    _check_range(conf_0_100, SCALE_MAX, "confidence")
    return conf_0_100 / SCALE_MAX


def ocr_label(confidence: float | None) -> str:
    """``"[OCR 91%]"`` for a stored 0-1 confidence; ``""`` for ``None`` (no OCR label).

    The percentage rounds half up (0.915 -> 92%). Raises ``ValueError`` outside 0-1.
    """
    if confidence is None:
        return ""
    _check_range(confidence, 1.0, "stored confidence")
    percent = (Decimal(repr(confidence)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return f"[OCR {int(percent)}%]"


def _check_range(value: float, high: float, name: str) -> None:
    """Reject NaN and anything outside ``0..high`` (NaN fails the chained comparison)."""
    if not 0.0 <= value <= high:
        raise ValueError(f"{name} must be in 0..{high:g}, got {value}")
