# PyMuPDF (pymupdf) ships without type hints, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for the PyMuPDF OCR engine on synthetic scans.

The shared contract (``contract.py``) runs against this engine with its regression limit. The
module carries the ``ocr`` marker. Tests that run Tesseract use the ``tesseract_ready``
fixture, which skips when the language data is not installed, so the build stays green on a
machine without Tesseract. The error-path tests do not run Tesseract and always run.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pymupdf
import pytest

from docsearch.common.errors import DocSearchError
from docsearch.ocr.base import OcrSettings, OcrUnavailableError
from docsearch.ocr.pymupdf_engine import PymupdfOcrEngine
from docsearch_testkit.pdf_gen import generate_set_a
from tests.ocr import contract

pytestmark = pytest.mark.ocr

# PyMuPDF's OCR wrapper merges some words, so this engine measures 2.0-2.7% on clean_300 where
# direct Tesseract gets 1.1% (D-036). The 2% product target is enforced on the default engine.
CER_TARGET = 0.035
REQUIRED_LANGUAGE_FILES = ("vie.traineddata", "eng.traineddata")


@pytest.fixture
def tesseract_ready() -> Iterator[None]:
    """Skip the test when Tesseract's language data is not installed."""
    try:
        folder = Path(pymupdf.get_tessdata())
    except RuntimeError:
        pytest.skip("Tesseract language data is not installed (TESSDATA_PREFIX)")
    missing = [name for name in REQUIRED_LANGUAGE_FILES if not (folder / name).is_file()]
    if missing:
        pytest.skip(f"Tesseract language files missing: {', '.join(missing)}")
    yield


def test_ocr_reads_a_scanned_page(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_reads_scanned_page(PymupdfOcrEngine(), tmp_path, CER_TARGET)


def test_ocr_mean_confidence_is_not_measured(tmp_path: Path, tesseract_ready: None) -> None:
    sample = contract.scan_set(tmp_path, 1)[0]
    result = PymupdfOcrEngine().ocr_page(sample.pdf, 1, OcrSettings())
    assert result.mean_confidence is None


def test_clean_300_profile_cer_within_regression_limit(
    tmp_path: Path, tesseract_ready: None
) -> None:
    contract.check_clean_profile_cer(PymupdfOcrEngine(), tmp_path, CER_TARGET)


def test_vietnamese_accents_survive(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_accents_survive(PymupdfOcrEngine(), tmp_path)


def test_out_of_range_page_raises_ocr_error(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_out_of_range_page(PymupdfOcrEngine(), tmp_path)


def test_missing_tessdata_raises_unavailable(tmp_path: Path) -> None:
    contract.check_missing_tessdata(PymupdfOcrEngine(), tmp_path)


def test_source_pdf_is_unchanged(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_source_unchanged(PymupdfOcrEngine(), tmp_path)


def test_pdf_page_bytes_are_searchable(tmp_path: Path, tesseract_ready: None) -> None:
    contract.check_pdf_page_searchable(PymupdfOcrEngine(), tmp_path)


def test_missing_tessdata_message_names_the_language(tmp_path: Path) -> None:
    source = generate_set_a(tmp_path / "source", count=1)[0]
    empty = tmp_path / "empty_tessdata"
    empty.mkdir()
    with pytest.raises(OcrUnavailableError, match="vie"):
        PymupdfOcrEngine().ocr_page(source, 1, OcrSettings(tessdata_dir=empty))


def test_errors_raised_here_are_docsearch_errors(tmp_path: Path) -> None:
    source = generate_set_a(tmp_path / "source", count=1)[0]
    empty = tmp_path / "empty_tessdata"
    empty.mkdir()
    with pytest.raises(DocSearchError):
        PymupdfOcrEngine().ocr_page(source, 1, OcrSettings(tessdata_dir=empty))
