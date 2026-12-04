"""Shared contract for every OCR engine: the behaviour all engines must have.

Each check takes an engine and a working folder and asserts one behaviour. The engine test
modules call them, one test per check, so every engine runs the same suite. The CER limit is a
parameter: the direct Tesseract engine uses the 2% target (D-036), the PyMuPDF engine its
regression limit. Checks raise ``AssertionError`` on failure and never skip; the calling
module decides when Tesseract is available.
"""

from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytest

from docsearch.accuracy.metrics import cer
from docsearch.ocr.base import OcrEngine, OcrError, OcrSettings, OcrUnavailableError
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import TruthFile, read_truth

PROFILE_DOCUMENTS = 4
SINGLE_PAGE_DOCUMENTS = 2
MIN_WORD_LENGTH = 4


@dataclass(frozen=True)
class ScanSample:
    """A clean_300 scan of a set A document and its ground truth."""

    pdf: Path
    truth: TruthFile


def scan_set(root: Path, count: int) -> list[ScanSample]:
    """Generate ``count`` set A documents and their clean_300 scans under ``root``.

    The OCR accuracy corpus leaves out the diacritic coverage block (isolated letters, which
    Tesseract cannot read; decision D-035). The prose keeps its Vietnamese diacritics.
    """
    source = root / "source"
    generate_set_a(source, count=count, coverage=False)
    scans = generate_scans(source, root / "scans", ["clean_300"])
    return [ScanSample(pdf=path, truth=read_truth(path)) for path in scans]


def sha256(path: Path) -> str:
    """Hex digest of the file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_reads_scanned_page(engine: OcrEngine, root: Path, cer_limit: float) -> None:
    """The first page of a clean scan is read with a CER below ``cer_limit``."""
    sample = scan_set(root, SINGLE_PAGE_DOCUMENTS)[0]
    result = engine.ocr_page(sample.pdf, 1, OcrSettings())
    error = cer(sample.truth.units[0].text, result.text)
    assert error < cer_limit, f"CER {error:.4f} on the first page, limit {cer_limit}"


def check_confidence_is_none_or_percent(engine: OcrEngine, root: Path) -> None:
    """The mean confidence is ``None`` or a value between 0 and 100."""
    sample = scan_set(root, SINGLE_PAGE_DOCUMENTS)[0]
    result = engine.ocr_page(sample.pdf, 1, OcrSettings())
    if result.mean_confidence is not None:
        assert 0 <= result.mean_confidence <= 100, "mean confidence outside 0-100"


def check_clean_profile_cer(engine: OcrEngine, root: Path, cer_limit: float) -> None:
    """Over every page of four clean scans, mean CER is below ``cer_limit``, with and
    without accents counted as errors."""
    samples = scan_set(root, PROFILE_DOCUMENTS)
    strict: list[float] = []
    folded: list[float] = []
    for sample in samples:
        for unit in sample.truth.units:
            result = engine.ocr_page(sample.pdf, unit.number, OcrSettings())
            strict.append(cer(unit.text, result.text))
            folded.append(cer(unit.text, result.text, ignore_accents=True))
    mean_strict = sum(strict) / len(strict)
    mean_folded = sum(folded) / len(folded)
    assert mean_strict < cer_limit, f"mean CER {mean_strict:.4f} over {len(strict)} pages"
    assert mean_folded < cer_limit, f"mean accent-insensitive CER {mean_folded:.4f}"


def check_accents_survive(engine: OcrEngine, root: Path) -> None:
    """Vietnamese diacritics of the truth text appear in the recognised text."""
    sample = scan_set(root, SINGLE_PAGE_DOCUMENTS)[0]
    truth_text = unicodedata.normalize("NFC", sample.truth.units[0].text)
    diacritics = {ch for ch in truth_text if len(unicodedata.normalize("NFD", ch)) > 1}
    assert diacritics, "the truth text must contain Vietnamese diacritics"
    result = engine.ocr_page(sample.pdf, 1, OcrSettings())
    recognised = unicodedata.normalize("NFC", result.text)
    assert any(ch in recognised for ch in diacritics), "no Vietnamese diacritic was recognised"


def check_out_of_range_page(engine: OcrEngine, root: Path) -> None:
    """Page 0 and the page after the last one raise ``OcrError``."""
    sample = scan_set(root, 1)[0]
    with pytest.raises(OcrError, match="out of range"):
        engine.ocr_page(sample.pdf, 0, OcrSettings())
    with pytest.raises(OcrError, match="out of range"):
        engine.ocr_page(sample.pdf, sample.truth.units[-1].number + 1, OcrSettings())


def check_missing_tessdata(engine: OcrEngine, root: Path) -> None:
    """An empty language folder raises ``OcrUnavailableError``."""
    source = generate_set_a(root / "source", count=1)[0]
    empty = root / "empty_tessdata"
    empty.mkdir()
    with pytest.raises(OcrUnavailableError):
        engine.ocr_page(source, 1, OcrSettings(tessdata_dir=empty))


def check_source_unchanged(engine: OcrEngine, root: Path) -> None:
    """OCR, including the searchable PDF, leaves the source file byte-identical."""
    sample = scan_set(root, 1)[0]
    before = sha256(sample.pdf)
    engine.ocr_page(sample.pdf, 1, OcrSettings(want_pdf_page=True))
    assert sha256(sample.pdf) == before, "the source PDF changed during OCR"


def check_pdf_page_searchable(engine: OcrEngine, root: Path) -> None:
    """``want_pdf_page`` gives a one-page PDF whose text layer holds the page's words."""
    sample = scan_set(root, SINGLE_PAGE_DOCUMENTS)[0]
    result = engine.ocr_page(sample.pdf, 1, OcrSettings(want_pdf_page=True))
    assert result.pdf_page_bytes is not None, "no PDF bytes were returned"
    with pymupdf.open(stream=result.pdf_page_bytes, filetype="pdf") as document:
        assert document.page_count == 1, "the searchable PDF must have one page"
        extracted = document[0].get_text()
    truth_words = [w for w in sample.truth.units[0].text.split() if len(w) >= MIN_WORD_LENGTH]
    assert any(word in extracted for word in truth_words), "no page word in the PDF text layer"
