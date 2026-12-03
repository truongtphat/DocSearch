# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for PDF page classification (text, scanned, mixed) on synthetic PDFs."""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from docsearch.common.errors import CorruptFileError, EncryptedFileError
from docsearch.config.settings import ClassifySettings
from docsearch.domain.enums import PageKind
from docsearch.extractors.pdf_classify import (
    ClassifiedPage,
    base_font_name,
    classify_page,
    classify_pdf,
)
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans

SCAN_PROFILES = ["office_scan", "poor_fax"]
SET_A_COUNT = 20
SET_A_SEED = 7
MIN_RATIO = 0.99
PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0
LONG_TEXT = "The quick brown fox jumps over the lazy dog. " * 3


def _image_bytes(width: int = 200, height: int = 200) -> bytes:
    buffer = io.BytesIO()
    Image.new("L", (width, height), 128).save(buffer, "PNG")
    return buffer.getvalue()


DEFAULT_SETTINGS = ClassifySettings()


def _text_page(doc: pymupdf.Document, text: str = LONG_TEXT) -> pymupdf.Page:
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 400), text, fontname="helv", fontsize=11)
    return page


def _build_text(doc: pymupdf.Document) -> None:
    _text_page(doc)


def _single_page_pdf(tmp_path: Path, build: Callable[[pymupdf.Document], None]) -> Path:
    doc = pymupdf.open()
    build(doc)
    path = tmp_path / "fixture.pdf"
    doc.save(str(path))
    doc.close()
    return path


def _only_page(path: Path, settings: ClassifySettings = DEFAULT_SETTINGS) -> ClassifiedPage:
    pages = list(classify_pdf(path, settings))
    assert len(pages) == 1
    return pages[0]


def _ratio(path_list: list[Path], kind: PageKind) -> tuple[int, int]:
    """Return (pages of ``kind``, all pages) over every PDF in ``path_list``."""
    matched = 0
    total = 0
    for path in path_list:
        for page in classify_pdf(path, ClassifySettings()):
            total += 1
            matched += page.classification.kind is kind
    return matched, total


@pytest.fixture(scope="module")
def set_a_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("set_a")
    generate_set_a(folder, count=SET_A_COUNT, seed=SET_A_SEED)
    return folder


@pytest.fixture(scope="module")
def scans_dir(tmp_path_factory: pytest.TempPathFactory, set_a_dir: Path) -> Path:
    folder = tmp_path_factory.mktemp("scans")
    generate_scans(set_a_dir, folder, SCAN_PROFILES)
    return folder


def test_text_pages_classified_text(set_a_dir: Path) -> None:
    pdfs = sorted(set_a_dir.rglob("*.pdf"))
    text_pages, total = _ratio(pdfs, PageKind.TEXT)
    assert total > 0
    assert text_pages / total >= MIN_RATIO


def test_fake_scans_classified_scanned(scans_dir: Path) -> None:
    pdfs = sorted(scans_dir.rglob("*.pdf"))
    scanned_pages, total = _ratio(pdfs, PageKind.SCANNED)
    assert total > 0
    assert scanned_pages / total >= MIN_RATIO


def test_mixed_page(tmp_path: Path) -> None:
    def build(doc: pymupdf.Document) -> None:
        page = _text_page(doc)
        page.insert_image(
            pymupdf.Rect(0, PAGE_HEIGHT / 2, PAGE_WIDTH, PAGE_HEIGHT),
            stream=_image_bytes(),
            keep_proportion=False,
        )

    page = _only_page(_single_page_pdf(tmp_path, build))
    assert page.classification.kind is PageKind.MIXED
    assert page.classification.visible_chars >= 100
    assert page.classification.image_coverage == pytest.approx(0.5, abs=0.02)


def test_invisible_text_layer_on_image_is_scanned(tmp_path: Path) -> None:
    def build(doc: pymupdf.Document) -> None:
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        page.insert_image(
            pymupdf.Rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT),
            stream=_image_bytes(),
            keep_proportion=False,
        )
        page.insert_text((72, 100), LONG_TEXT, fontname="helv", fontsize=11, render_mode=3)

    page = _only_page(_single_page_pdf(tmp_path, build))
    assert page.classification.kind is PageKind.SCANNED
    assert page.classification.invisible_chars > 0
    assert page.classification.visible_chars == 0
    assert page.text == ""


def test_logo_only_is_text(tmp_path: Path) -> None:
    def build(doc: pymupdf.Document) -> None:
        page = _text_page(doc)
        logo_area = PAGE_WIDTH * PAGE_HEIGHT * 0.05
        logo_width = 150.0
        logo_height = logo_area / logo_width
        page.insert_image(
            pymupdf.Rect(0, 0, logo_width, logo_height),
            stream=_image_bytes(),
            keep_proportion=False,
        )

    page = _only_page(_single_page_pdf(tmp_path, build))
    assert page.classification.kind is PageKind.TEXT
    assert page.classification.image_coverage == pytest.approx(0.05, abs=0.01)


def test_blank_page_is_text_zero_chars(tmp_path: Path) -> None:
    def build(doc: pymupdf.Document) -> None:
        doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)

    page = _only_page(_single_page_pdf(tmp_path, build))
    assert page.classification.kind is PageKind.TEXT
    assert page.classification.visible_chars == 0
    assert page.classification.invisible_chars == 0
    assert page.classification.image_coverage == 0.0
    assert page.text == ""


def test_text_page_reports_visible_text_and_fonts(tmp_path: Path) -> None:
    path = _single_page_pdf(tmp_path, _build_text)
    page = _only_page(path)
    assert page.number == 1
    assert page.classification.kind is PageKind.TEXT
    assert "quick brown fox" in page.text
    assert page.classification.font_names
    assert all("+" not in name for name in page.classification.font_names)


def test_encrypted_pdf_raises(tmp_path: Path) -> None:
    doc = pymupdf.open()
    _text_page(doc)
    path = tmp_path / "locked.pdf"
    doc.save(str(path), encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x")
    doc.close()
    with pytest.raises(EncryptedFileError) as info:
        list(classify_pdf(path, ClassifySettings()))
    assert info.value.path == path


def test_truncated_pdf_raises_corrupt(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for _ in range(3):
        _text_page(doc)
    full = tmp_path / "full.pdf"
    doc.save(str(full))
    doc.close()
    data = full.read_bytes()
    truncated = tmp_path / "truncated.pdf"
    truncated.write_bytes(data[: len(data) // 2])
    with pytest.raises(CorruptFileError) as info:
        list(classify_pdf(truncated, ClassifySettings()))
    assert info.value.path == truncated


def test_thresholds_are_settings_driven(tmp_path: Path) -> None:
    def build(doc: pymupdf.Document) -> None:
        page = _text_page(doc, text="Short note with about thirty chars")
        page.insert_image(
            pymupdf.Rect(0, PAGE_HEIGHT * 0.4, PAGE_WIDTH, PAGE_HEIGHT * 0.8),
            stream=_image_bytes(),
            keep_proportion=False,
        )

    path = _single_page_pdf(tmp_path, build)
    default = _only_page(path, ClassifySettings())
    assert default.classification.kind is PageKind.MIXED
    higher_coverage = _only_page(path, ClassifySettings(mixed_image_coverage=0.5))
    assert higher_coverage.classification.kind is PageKind.TEXT
    higher_min = _only_page(path, ClassifySettings(min_text_chars=500))
    assert higher_min.classification.kind is PageKind.SCANNED


def test_font_names_strip_subset_prefix() -> None:
    assert base_font_name("ABCDEF+Arial-BoldMT") == "Arial-BoldMT"
    assert base_font_name("Helvetica") == "Helvetica"


def test_classify_page_returns_same_kind_as_pdf_iterator(tmp_path: Path) -> None:
    path = _single_page_pdf(tmp_path, _build_text)
    doc = pymupdf.open(str(path))
    try:
        direct = classify_page(doc.load_page(0), DEFAULT_SETTINGS)
    finally:
        doc.close()
    assert direct.kind is _only_page(path).classification.kind
    assert direct.kind is PageKind.TEXT
