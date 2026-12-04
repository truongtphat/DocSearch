# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for the PDF extractor: exact text on set A, scanned/mixed pages, errors, registry."""

from __future__ import annotations

import io
import types
import unicodedata
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from docsearch.common.errors import CorruptFileError, EncryptedFileError, UnsupportedFileError
from docsearch.domain.enums import FileKind, PageKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import builtin_registry
from docsearch.extractors import pdf as pdf_module
from docsearch.extractors.pdf import PdfExtractor
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import iter_truth, normalize_for_compare

SET_A_COUNT = 60
SET_A_SEED = 1234
FONT = "notos"
PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0
BEN_B_LINE = "Bên B có trách nhiệm thanh to-"
BEN_B_NEXT = "án đầy đủ trong vòng 30 ngày."


def _png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("L", (400, 400), 128).save(buffer, "PNG")
    return buffer.getvalue()


def _draw_lines(page: pymupdf.Page, lines: list[str], top: float = 80.0) -> None:
    font = pymupdf.Font(FONT)
    page.insert_font(fontname=FONT, fontbuffer=font.buffer)
    for offset, line in enumerate(lines):
        page.insert_text((56, top + offset * 15), line, fontname=FONT, fontsize=11)


def _save(doc: pymupdf.Document, path: Path) -> Path:
    doc.save(str(path))
    doc.close()
    return path


def _pdf_with(tmp_path: Path, name: str, pages: list[list[str]]) -> Path:
    doc = pymupdf.open()
    for lines in pages:
        _draw_lines(doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT), lines)
    return _save(doc, tmp_path / name)


def _pages(path: Path) -> list[ExtractedPage]:
    return list(PdfExtractor().iter_pages(path))


def _text_of(path: Path) -> str:
    pages = _pages(path)
    assert len(pages) == 1
    text = pages[0].text
    assert text is not None
    return text


def test_set_a_text_matches_ground_truth_on_every_page(tmp_path: Path) -> None:
    set_a = generate_set_a(tmp_path / "set_a", count=SET_A_COUNT, seed=SET_A_SEED)
    assert set_a
    mismatches: list[str] = []
    compared = 0
    for doc_path, truth in iter_truth(tmp_path / "set_a"):
        pages = _pages(doc_path)
        assert [page.number for page in pages] == [unit.number for unit in truth.units]
        for page, unit in zip(pages, truth.units, strict=True):
            compared += 1
            if page.text is None or normalize_for_compare(page.text) != normalize_for_compare(
                unit.text
            ):
                mismatches.append(f"{truth.file} page {unit.number}")
    assert compared > SET_A_COUNT
    assert mismatches == []


def test_units_are_numbered_from_one_and_come_from_the_text_layer(tmp_path: Path) -> None:
    path = _pdf_with(tmp_path, "three.pdf", [["Trang một"], ["Trang hai"], ["Trang ba"]])
    pages = _pages(path)
    assert [page.number for page in pages] == [1, 2, 3]
    assert all(page.source is TextSource.TEXT for page in pages)
    assert all(not page.needs_ocr for page in pages)
    assert [page.text for page in pages] == ["Trang một", "Trang hai", "Trang ba"]


def test_output_text_is_nfc(tmp_path: Path) -> None:
    decomposed = unicodedata.normalize("NFD", "Hợp đồng thuê nhà số 12")
    path = _pdf_with(tmp_path, "nfd.pdf", [[decomposed]])
    text = _text_of(path)
    assert text == unicodedata.normalize("NFC", decomposed)
    assert unicodedata.is_normalized("NFC", text)


def test_line_break_hyphen_is_joined_and_real_hyphen_kept(tmp_path: Path) -> None:
    lines = [BEN_B_LINE, BEN_B_NEXT, "Mã số 2023-", "12 trang."]
    text = _text_of(_pdf_with(tmp_path, "hyphen.pdf", [lines]))
    expected = "Bên B có trách nhiệm thanh toán đầy đủ trong vòng 30 ngày.\nMã số 2023-\n12 trang."
    assert text == expected


def test_reading_order_is_top_to_bottom(tmp_path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _draw_lines(page, ["Dòng dưới cùng"], top=300.0)
    _draw_lines(page, ["Dòng trên cùng"], top=100.0)
    text = _text_of(_save(doc, tmp_path / "order.pdf"))
    assert text.split("\n") == ["Dòng trên cùng", "Dòng dưới cùng"]


def test_scanned_page_needs_ocr_and_has_no_text(tmp_path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_image(page.rect, stream=_png_bytes())
    path = _save(doc, tmp_path / "scan.pdf")
    pages = _pages(path)
    assert len(pages) == 1
    assert pages[0].needs_ocr is True
    assert pages[0].text is None
    assert pages[0].number == 1


def test_mixed_page_keeps_its_text_layer_and_skips_ocr(tmp_path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _draw_lines(page, ["Báo cáo quý có lớp chữ đầy đủ để đọc được", "Tổng doanh thu quý này"])
    page.insert_image(pymupdf.Rect(0, 400, PAGE_WIDTH, PAGE_HEIGHT), stream=_png_bytes())
    pages = _pages(_save(doc, tmp_path / "mixed.pdf"))
    assert pages[0].needs_ocr is False
    assert pages[0].text is not None
    assert "Tổng doanh thu quý này" in pages[0].text


def test_legacy_font_text_is_flagged_and_normal_text_is_not(tmp_path: Path) -> None:
    legacy_line = "Ñoù laø moät vaên baûn coù nhieàu chöõ kieåu cuõ Ñoù laø moät vaên baûn"
    legacy = _pages(_pdf_with(tmp_path, "legacy.pdf", [[legacy_line]]))[0]
    normal = _pages(_pdf_with(tmp_path, "normal.pdf", [["Hợp đồng thuê nhà số 12 năm 2024"]]))[0]
    assert legacy.legacy_font is True
    assert normal.legacy_font is False


def test_legacy_font_page_is_decoded_by_its_font_names(monkeypatch: pytest.MonkeyPatch) -> None:
    """Page-level check with a fake page: a PDF whose BaseFont is VNI-* is not generated here."""
    _fake_page(monkeypatch, ("ABCDEF+VNI-Times",), "Hôïp ñoàng")
    page = PdfExtractor()._extract_page(_fake_doc(), 0, Path("legacy-font.pdf"))
    assert page.text == "Hợp đồng"
    assert page.legacy_font is True


def test_unicode_page_with_normal_font_is_not_decoded(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_page(monkeypatch, ("Arial",), "Hợp đồng thuê nhà")
    page = PdfExtractor()._extract_page(_fake_doc(), 0, Path("normal-font.pdf"))
    assert page.text == "Hợp đồng thuê nhà"
    assert page.legacy_font is False


def _fake_page(monkeypatch: pytest.MonkeyPatch, font_names: tuple[str, ...], text: str) -> None:
    classification = types.SimpleNamespace(kind=PageKind.TEXT, font_names=font_names)
    monkeypatch.setattr(pdf_module, "classify_page", lambda page, settings: classification)
    monkeypatch.setattr(pdf_module, "page_text", lambda page: text)


def _fake_doc() -> types.SimpleNamespace:
    return types.SimpleNamespace(load_page=lambda index: object())


def test_encrypted_pdf_raises_encrypted_error(tmp_path: Path) -> None:
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 80), "Nội dung bí mật", fontname="helv")
    path = tmp_path / "locked.pdf"
    doc.save(
        str(path),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner-not-real",
        user_pw="user-not-real",
    )
    doc.close()
    with pytest.raises(EncryptedFileError):
        _pages(path)


def test_truncated_pdf_raises_corrupt_error(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for index in range(3):
        doc.new_page().insert_text((50, 80), f"Trang {index} nội dung kiểm thử", fontname="helv")
    full = _save(doc, tmp_path / "full.pdf")
    truncated = tmp_path / "truncated.pdf"
    truncated.write_bytes(full.read_bytes()[: full.stat().st_size // 2])
    with pytest.raises(CorruptFileError):
        _pages(truncated)


@pytest.mark.parametrize(
    "content",
    [b"", b"this is not a pdf at all " * 20, b"%PDF-1.4\n% truncated header"],
    ids=["empty", "text", "header_only"],
)
def test_empty_or_fake_pdf_raises_corrupt_error(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "fake.pdf"
    path.write_bytes(content)
    with pytest.raises(CorruptFileError):
        _pages(path)


def test_errors_surface_when_iteration_starts_not_when_created(tmp_path: Path) -> None:
    path = tmp_path / "junk.pdf"
    path.write_bytes(b"junk" * 50)
    iterator = PdfExtractor().iter_pages(path)
    with pytest.raises(CorruptFileError):
        next(iterator)


def test_iter_pages_is_a_lazy_generator(tmp_path: Path) -> None:
    path = _pdf_with(tmp_path, "lazy.pdf", [["Một"], ["Hai"], ["Ba"]])
    iterator = PdfExtractor().iter_pages(path)
    assert isinstance(iterator, types.GeneratorType)
    first = next(iterator)
    assert first.number == 1
    assert [page.number for page in iterator] == [2, 3]


def test_can_handle_accepts_sniffed_pdf_only(tmp_path: Path) -> None:
    extractor = PdfExtractor()
    assert extractor.can_handle(tmp_path / "a.pdf", FileKind.PDF) is True
    assert extractor.can_handle(tmp_path / "a.docx", FileKind.DOCX) is False
    assert extractor.can_handle(tmp_path / "a.pdf", FileKind.UNKNOWN) is False


def test_builtin_registry_resolves_pdf_from_sniffed_kind(tmp_path: Path) -> None:
    path = _pdf_with(tmp_path, "reg.pdf", [["Hợp đồng"]])
    extractor = builtin_registry().resolve(path, FileKind.PDF)
    assert isinstance(extractor, PdfExtractor)
    assert [page.text for page in extractor.iter_pages(path)] == ["Hợp đồng"]


def test_builtin_registry_still_rejects_kinds_without_extractor(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFileError):
        builtin_registry().resolve(tmp_path / "a.xlsx", FileKind.XLSX)


def test_numbering_continues_across_scanned_pages(tmp_path: Path) -> None:
    doc = pymupdf.open()
    _draw_lines(doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT), ["Trang đầu có chữ"])
    scanned = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    scanned.insert_image(scanned.rect, stream=_png_bytes())
    _draw_lines(doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT), ["Trang cuối có chữ"])
    pages = _pages(_save(doc, tmp_path / "scan_mix.pdf"))
    assert [page.number for page in pages] == [1, 2, 3]
    assert [page.needs_ocr for page in pages] == [False, True, False]
