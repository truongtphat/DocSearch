"""OCR benchmark grid: configurations, per-page measurements, summaries and the recommendation.

Preprocessing is only measured with Tesseract: the PyMuPDF engine cannot take a preprocessed
image (D-038), so there is no PyMuPDF row with preprocessing on.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

ENGINE_PYMUPDF = "pymupdf"
ENGINE_TESSERACT = "tesseract"
MODEL_FAST = "fast"
MODEL_BEST = "best"
DPIS: tuple[int, ...] = (200, 300, 400)
QUICK_DPIS: tuple[int, ...] = (300,)
MODELS: tuple[str, ...] = (MODEL_FAST, MODEL_BEST)
PROFILES: tuple[str, ...] = ("clean_300", "office_scan", "poor_fax", "phone_photo")
# Ties in CER are judged at 0.01 percentage points; the faster configuration then wins.
CER_TIE_DECIMALS = 4


@dataclass(frozen=True)
class OcrConfig:
    """One OCR setting of the grid.

    Attributes:
        engine: ``pymupdf`` or ``tesseract``.
        dpi: Resolution the page is rendered at for OCR.
        model: ``fast`` (tessdata_fast) or ``best`` (tessdata_best).
        preprocess: Deskew and contrast normalisation before OCR (Tesseract only).
    """

    engine: str
    dpi: int
    model: str
    preprocess: bool

    @property
    def label(self) -> str:
        """Human-readable name of the configuration, used in reports."""
        state = "on" if self.preprocess else "off"
        return f"{self.engine}, {self.dpi} DPI, {self.model}, preprocess {state}"


def build_grid(dpis: Sequence[int] = DPIS, models: Sequence[str] = MODELS) -> list[OcrConfig]:
    """Every DPI x model x engine/preprocessing combination, in report order.

    For each DPI and model: PyMuPDF (no preprocessing), Tesseract (no preprocessing) and
    Tesseract with preprocessing. Three rows per DPI and model, so six per DPI.
    """
    grid: list[OcrConfig] = []
    for dpi in dpis:
        for model in models:
            grid.append(OcrConfig(ENGINE_PYMUPDF, dpi, model, preprocess=False))
            grid.append(OcrConfig(ENGINE_TESSERACT, dpi, model, preprocess=False))
            grid.append(OcrConfig(ENGINE_TESSERACT, dpi, model, preprocess=True))
    return grid


@dataclass(frozen=True)
class PageCase:
    """One page to OCR together with its ground truth.

    Attributes:
        set_name: Scan profile for set A, ``set_b`` for the owner's samples.
        page: 1-based page number inside ``pdf``.
        pdf: The scanned (or real) PDF; it is only read.
        truth: Exact text of the page.
    """

    set_name: str
    page: int
    pdf: Path
    truth: str


@dataclass(frozen=True)
class Measurement:
    """The result of OCR on one page with one configuration."""

    profile: str
    config: OcrConfig
    cer: float
    cer_no_accent: float
    seconds: float
    peak_mb: float


@dataclass(frozen=True)
class Summary:
    """Aggregate of the measurements of one configuration on one profile.

    ``cer``, ``cer_no_accent`` and ``sec_per_page`` are means over pages; ``peak_mb`` is the
    largest peak over the pages.
    """

    profile: str
    config: OcrConfig
    pages: int
    cer: float
    cer_no_accent: float
    sec_per_page: float
    peak_mb: float


def summarize(measurements: Iterable[Measurement]) -> list[Summary]:
    """Group the measurements by profile and configuration, in first-seen order."""
    groups: dict[tuple[str, OcrConfig], list[Measurement]] = {}
    for measurement in measurements:
        groups.setdefault((measurement.profile, measurement.config), []).append(measurement)
    return [_summary(rows) for rows in groups.values()]


def _summary(rows: Sequence[Measurement]) -> Summary:
    first = rows[0]
    return Summary(
        profile=first.profile,
        config=first.config,
        pages=len(rows),
        cer=statistics.fmean(row.cer for row in rows),
        cer_no_accent=statistics.fmean(row.cer_no_accent for row in rows),
        sec_per_page=statistics.fmean(row.seconds for row in rows),
        peak_mb=max(row.peak_mb for row in rows),
    )


def recommend(summaries: Iterable[Summary]) -> dict[str, Summary]:
    """The best configuration per profile: lowest CER, ties broken by seconds per page."""
    best: dict[str, Summary] = {}
    for summary in summaries:
        current = best.get(summary.profile)
        if current is None or _rank(summary) < _rank(current):
            best[summary.profile] = summary
    return best


def _rank(summary: Summary) -> tuple[float, float]:
    return (round(summary.cer, CER_TIE_DECIMALS), summary.sec_per_page)
