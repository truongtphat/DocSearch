"""OCR engine plugins and page preprocessing for scanned pages. Protocol and registry.

`OcrEngineRegistry` is built by the composition root from `builtin_engines()` and passed on by
constructor injection. Adding an engine means adding a module and listing it in
`builtin_engines()`; no other core code changes.
"""

from __future__ import annotations

from docsearch.ocr.base import OcrEngine
from docsearch.ocr.preprocess import (
    AutoRotateStep,
    DenoiseStep,
    DeskewStep,
    NormalizeStep,
    PreprocessStep,
)
from docsearch.ocr.pymupdf_engine import PymupdfOcrEngine
from docsearch.ocr.tesseract_engine import TesseractEngine


def builtin_engines() -> tuple[OcrEngine, ...]:
    """The OCR engines shipped with DocSearch: direct Tesseract and PyMuPDF's Tesseract binding."""
    return (PymupdfOcrEngine(), TesseractEngine())


def builtin_steps() -> tuple[PreprocessStep, ...]:
    """The preprocessing steps shipped with DocSearch, for a ``StepRegistry``."""
    return (DeskewStep(), NormalizeStep(), DenoiseStep(), AutoRotateStep())
