# PyMuPDF ships without type hints, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Searchable copy assembly (M3-T09): text pages as-is, OCR'd pages replaced, atomic write.

The PDFs are generated here with synthetic text. The real-Tesseract test carries the ``ocr``
marker and skips when the program or its English data is missing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

import pymupdf
import pytest

from docsearch.common.errors import DocSearchError
from docsearch.ocr.base import OcrSettings, OcrUnavailableError, check_language_data
from docsearch.ocr.searchable_copy import CopyError, build_searchable_copy
from docsearch.ocr.tesseract_engine import TesseractEngine, find_tesseract_exe, tessdata_folder

FONT = "helv"
PAGE = (595, 842)


def make_pdf(path: Path, texts: Sequence[str], *, size: float = 11) -> Path:
    """A PDF with one page per text; the text is a real text layer."""
    doc = pymupdf.open()
    try:
        for text in texts:
            page = doc.new_page(width=PAGE[0], height=PAGE[1])
            page.insert_text((56, 100), text, fontname=FONT, fontsize=size)
        doc.save(str(path))
    finally:
        doc.close()
    return path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def page_texts(path: Path) -> list[str]:
    """The text layer of every page, read with ``get_text``."""
    doc = pymupdf.open(str(path))
    try:
        return [page.get_text() for page in doc]
    finally:
        doc.close()


def test_text_pages_are_copied_as_they_are(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["first clause text", "second clause text"])
    dest = tmp_path / "copy.pdf"

    build_searchable_copy(source, {}, dest)

    assert page_texts(dest) == page_texts(source)


def test_ocr_page_replaces_the_scanned_page(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page one", "scanned page two"])
    ocr_page = make_pdf(tmp_path / "ocr-2.pdf", ["recognised marker two"])
    dest = tmp_path / "copy.pdf"

    build_searchable_copy(source, {2: ocr_page}, dest)

    texts = page_texts(dest)
    assert len(texts) == 2
    assert "text page one" in texts[0]
    assert "recognised marker two" in texts[1]
    assert "scanned page two" not in texts[1]


def test_source_bytes_are_unchanged_by_the_build(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page one", "scanned page two"])
    ocr_page = make_pdf(tmp_path / "ocr-2.pdf", ["recognised marker two"])
    before = sha256(source)

    build_searchable_copy(source, {2: ocr_page}, tmp_path / "copy.pdf")

    assert sha256(source) == before


def test_success_leaves_no_tmp_file(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page"])
    dest = tmp_path / "copy.pdf"

    build_searchable_copy(source, {}, dest)

    assert dest.is_file()
    assert not dest.with_suffix(".tmp").exists()


def test_failed_page_leaves_no_copy_and_no_tmp_file(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page", "scanned page"])
    broken = tmp_path / "ocr-2.pdf"
    broken.write_bytes(b"this is not a PDF")
    dest = tmp_path / "copy.pdf"

    with pytest.raises(CopyError):
        build_searchable_copy(source, {2: broken}, dest)

    assert not dest.exists()
    assert not dest.with_suffix(".tmp").exists()


def test_failure_keeps_an_existing_copy_as_it_was(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page", "scanned page"])
    broken = tmp_path / "ocr-2.pdf"
    broken.write_bytes(b"this is not a PDF")
    dest = tmp_path / "copy.pdf"
    dest.write_bytes(b"previous copy")

    with pytest.raises(CopyError):
        build_searchable_copy(source, {2: broken}, dest)

    assert dest.read_bytes() == b"previous copy"
    assert not dest.with_suffix(".tmp").exists()


def test_unreadable_source_raises_a_docsearch_error(tmp_path: Path) -> None:
    source = tmp_path / "missing.pdf"
    dest = tmp_path / "copy.pdf"

    with pytest.raises(DocSearchError):
        build_searchable_copy(source, {}, dest)

    assert not dest.exists()
    assert not dest.with_suffix(".tmp").exists()


def test_ocr_page_with_two_pages_is_rejected(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "source.pdf", ["text page", "scanned page"])
    two_pages = make_pdf(tmp_path / "ocr-2.pdf", ["one", "two"])
    dest = tmp_path / "copy.pdf"

    with pytest.raises(CopyError):
        build_searchable_copy(source, {2: two_pages}, dest)

    assert not dest.exists()


def _scan_of(path: Path, text: str) -> Path:
    """A scanned-looking PDF: one page that is only an image of ``text``."""
    rendered = pymupdf.open()
    try:
        page = rendered.new_page(width=PAGE[0], height=PAGE[1])
        page.insert_text((40, 120), text, fontname=FONT, fontsize=36)
        png = page.get_pixmap(dpi=300).tobytes("png")
    finally:
        rendered.close()
    scan = pymupdf.open()
    try:
        page = scan.new_page(width=PAGE[0], height=PAGE[1])
        page.insert_image(page.rect, stream=png)
        scan.save(str(path))
    finally:
        scan.close()
    return path


@pytest.mark.ocr
def test_real_tesseract_copy_is_text_searchable(tmp_path: Path) -> None:
    try:
        find_tesseract_exe(None)
    except OcrUnavailableError:
        pytest.skip("the Tesseract program is not installed")
    try:
        check_language_data(tessdata_folder(OcrSettings()), "eng")
    except OcrUnavailableError:
        pytest.skip("Tesseract English data is missing (TESSDATA_PREFIX)")
    scan = _scan_of(tmp_path / "scan.pdf", "invoice ledger 2026")
    before = sha256(scan)
    settings = OcrSettings(languages="eng", want_pdf_page=True)
    result = TesseractEngine().ocr_page(scan, 1, settings)
    assert result.pdf_page_bytes is not None
    ocr_page = tmp_path / "ocr-1.pdf"
    ocr_page.write_bytes(result.pdf_page_bytes)
    dest = tmp_path / "copy.pdf"

    build_searchable_copy(scan, {1: ocr_page}, dest)

    found = page_texts(dest)[0].lower()
    assert "invoice" in found
    assert "ledger" in found
    assert sha256(scan) == before
