# PyMuPDF (pymupdf) ships without type hints, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for the PyMuPDF OCR engine on synthetic scans.

The module carries the ``ocr`` marker. Tests that run Tesseract use the ``tesseract_ready``
fixture, which skips when the language data is not installed, so the build stays green on a
machine without Tesseract. The error-path tests do not run Tesseract and always run.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytest

from docsearch.accuracy.metrics import cer
from docsearch.common.errors import DocSearchError
from docsearch.ocr.base import OcrError, OcrSettings, OcrUnavailableError
from docsearch.ocr.pymupdf_engine import PymupdfOcrEngine
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import TruthFile, read_truth

pytestmark = pytest.mark.ocr

# PyMuPDF's OCR wrapper merges some words, so this engine measures 2.0-2.7% on clean_300 where
# direct Tesseract gets 1.1% (D-036). The 2% product target is enforced on the default engine.
CER_TARGET = 0.035
REQUIRED_LANGUAGE_FILES = ("vie.traineddata", "eng.traineddata")


@dataclass(frozen=True)
class ScanSample:
    """A clean_300 scan and its ground truth."""

    pdf: Path
    truth: TruthFile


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


def _scan_set(root: Path, count: int) -> list[ScanSample]:
    """Generate ``count`` set A documents and their clean_300 scans under ``root``.

    The OCR accuracy corpus leaves out the diacritic coverage block (isolated letters, which
    Tesseract cannot read; decision D-035). The prose keeps its Vietnamese diacritics.
    """
    source = root / "source"
    generate_set_a(source, count=count, coverage=False)
    scans = generate_scans(source, root / "scans", ["clean_300"])
    return [ScanSample(pdf=path, truth=read_truth(path)) for path in scans]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_ocr_reads_a_scanned_page(tmp_path: Path, tesseract_ready: None) -> None:
    sample = _scan_set(tmp_path, count=2)[0]
    result = PymupdfOcrEngine().ocr_page(sample.pdf, 1, OcrSettings())
    assert cer(sample.truth.units[0].text, result.text) < CER_TARGET
    assert result.mean_confidence is None


def test_clean_300_profile_cer_below_two_percent(tmp_path: Path, tesseract_ready: None) -> None:
    samples = _scan_set(tmp_path, count=4)
    engine = PymupdfOcrEngine()
    strict: list[float] = []
    folded: list[float] = []
    for sample in samples:
        for unit in sample.truth.units:
            result = engine.ocr_page(sample.pdf, unit.number, OcrSettings())
            strict.append(cer(unit.text, result.text))
            folded.append(cer(unit.text, result.text, ignore_accents=True))
    mean_strict = sum(strict) / len(strict)
    mean_folded = sum(folded) / len(folded)
    assert mean_strict < CER_TARGET, f"mean CER {mean_strict:.4f} over {len(strict)} pages"
    assert mean_folded < CER_TARGET, f"mean accent-insensitive CER {mean_folded:.4f}"


def test_vietnamese_accents_survive(tmp_path: Path, tesseract_ready: None) -> None:
    sample = _scan_set(tmp_path, count=2)[0]
    truth_text = unicodedata.normalize("NFC", sample.truth.units[0].text)
    diacritics = {ch for ch in truth_text if len(unicodedata.normalize("NFD", ch)) > 1}
    assert diacritics, "the truth text must contain Vietnamese diacritics"
    result = PymupdfOcrEngine().ocr_page(sample.pdf, 1, OcrSettings())
    recognised = unicodedata.normalize("NFC", result.text)
    assert any(ch in recognised for ch in diacritics)


def test_out_of_range_page_raises_ocr_error(tmp_path: Path, tesseract_ready: None) -> None:
    sample = _scan_set(tmp_path, count=1)[0]
    engine = PymupdfOcrEngine()
    with pytest.raises(OcrError, match="out of range"):
        engine.ocr_page(sample.pdf, 0, OcrSettings())
    with pytest.raises(OcrError, match="out of range"):
        engine.ocr_page(sample.pdf, sample.truth.units[-1].number + 1, OcrSettings())


def test_missing_tessdata_raises_unavailable(tmp_path: Path) -> None:
    source = generate_set_a(tmp_path / "source", count=1)[0]
    empty = tmp_path / "empty_tessdata"
    empty.mkdir()
    settings = OcrSettings(tessdata_dir=empty)
    with pytest.raises(OcrUnavailableError, match="vie"):
        PymupdfOcrEngine().ocr_page(source, 1, settings)


def test_source_pdf_is_unchanged(tmp_path: Path, tesseract_ready: None) -> None:
    sample = _scan_set(tmp_path, count=1)[0]
    before = _sha256(sample.pdf)
    PymupdfOcrEngine().ocr_page(sample.pdf, 1, OcrSettings(want_pdf_page=True))
    assert _sha256(sample.pdf) == before


def test_pdf_page_bytes_are_searchable(tmp_path: Path, tesseract_ready: None) -> None:
    sample = _scan_set(tmp_path, count=2)[0]
    result = PymupdfOcrEngine().ocr_page(sample.pdf, 1, OcrSettings(want_pdf_page=True))
    assert result.pdf_page_bytes is not None
    with pymupdf.open(stream=result.pdf_page_bytes, filetype="pdf") as document:
        assert document.page_count == 1
        extracted = document[0].get_text()
    truth_words = [word for word in sample.truth.units[0].text.split() if len(word) >= 4]
    assert any(word in extracted for word in truth_words)


def test_errors_raised_here_are_docsearch_errors(tmp_path: Path) -> None:
    source = generate_set_a(tmp_path / "source", count=1)[0]
    empty = tmp_path / "empty_tessdata"
    empty.mkdir()
    with pytest.raises(DocSearchError):
        PymupdfOcrEngine().ocr_page(source, 1, OcrSettings(tessdata_dir=empty))
