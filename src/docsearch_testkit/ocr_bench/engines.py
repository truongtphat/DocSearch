# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""The real OCR function of the benchmark: the shipped engines, with preprocessing for Tesseract.

Preprocessing (deskew + normalise, the first two built-in steps) runs on the rendered page
image. The result is written to a one-page PDF in a scratch folder, and the shipped
``TesseractEngine`` OCRs that PDF at the same DPI. So the preprocessed rows use the same
Tesseract code path as the plain rows, and only the image differs.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import pymupdf
from PIL import Image

from docsearch.ocr import builtin_steps
from docsearch.ocr.base import (
    DEFAULT_LANGUAGES,
    OcrSettings,
    check_language_data,
    find_tesseract_exe,
)
from docsearch.ocr.pdf_pages import open_read_only, select_page
from docsearch.ocr.preprocess import StepRegistry
from docsearch.ocr.pymupdf_engine import PymupdfOcrEngine
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch_testkit.ocr_bench.grid import ENGINE_PYMUPDF, MODEL_BEST, OcrConfig

APP_FOLDER = "DocSearchDev"
TESSDATA_FAST_NAME = "tessdata_fast"
TESSDATA_BEST_NAME = "tessdata_best"
PREPROCESS_STEPS: tuple[str, ...] = ("deskew", "normalize")
PDF_POINTS_PER_INCH = 72.0
GREY = "L"
PAGE_NAME = "page.pdf"
PNG_FORMAT = "PNG"


@dataclass(frozen=True)
class TessdataFolders:
    """The two language-data folders the grid compares."""

    fast: Path
    best: Path

    def for_model(self, model: str) -> Path:
        """The folder of a model name (``fast`` or ``best``)."""
        return self.best if model == MODEL_BEST else self.fast

    def check(self) -> None:
        """Raise ``OcrUnavailableError`` when a folder lacks a language file the grid needs."""
        check_language_data(self.fast, DEFAULT_LANGUAGES)
        check_language_data(self.best, DEFAULT_LANGUAGES)


def default_tessdata() -> TessdataFolders:
    """The developer folders under ``%LOCALAPPDATA%\\DocSearchDev``."""
    local = os.environ.get("LOCALAPPDATA", "").strip()
    base = Path(local) if local else Path.home() / "AppData" / "Local"
    root = base / APP_FOLDER
    return TessdataFolders(fast=root / TESSDATA_FAST_NAME, best=root / TESSDATA_BEST_NAME)


class RealOcr:
    """OCR function for :class:`OcrConfig` using the shipped engines."""

    def __init__(self, tessdata: TessdataFolders) -> None:
        self._tessdata = tessdata
        self._pymupdf = PymupdfOcrEngine()
        self._tesseract = TesseractEngine()

    def __call__(self, config: OcrConfig, pdf: Path, page: int) -> str:
        """Text of page ``page`` of ``pdf`` under ``config``. The PDF is only read."""
        settings = OcrSettings(dpi=config.dpi, tessdata_dir=self._tessdata.for_model(config.model))
        if config.engine == ENGINE_PYMUPDF:
            return self._pymupdf.ocr_page(pdf, page, settings).text
        if not config.preprocess:
            return self._tesseract.ocr_page(pdf, page, settings).text
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch) / PAGE_NAME
            _write_preprocessed_pdf(pdf, page, config.dpi, target)
            return self._tesseract.ocr_page(target, 1, settings).text


def preflight(tessdata: TessdataFolders) -> None:
    """Fail before any work when Tesseract or a language file is missing."""
    find_tesseract_exe(None)
    tessdata.check()


def _write_preprocessed_pdf(pdf: Path, page: int, dpi: int, target: Path) -> None:
    image = _render_grey(pdf, page, dpi)
    pipeline = StepRegistry(builtin_steps()).pipeline(PREPROCESS_STEPS)
    processed = pipeline.apply(image)
    out = pymupdf.open()
    try:
        width = processed.width * PDF_POINTS_PER_INCH / dpi
        height = processed.height * PDF_POINTS_PER_INCH / dpi
        new_page = out.new_page(width=width, height=height)
        buffer = BytesIO()
        processed.save(buffer, format=PNG_FORMAT)
        new_page.insert_image(new_page.rect, stream=buffer.getvalue())
        out.save(str(target))
    finally:
        out.close()


def _render_grey(pdf: Path, page_no: int, dpi: int) -> Image.Image:
    document = open_read_only(pdf)
    try:
        page = select_page(document, page_no, pdf)
        pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        return Image.frombytes(GREY, (pixmap.width, pixmap.height), pixmap.samples)
    finally:
        document.close()
