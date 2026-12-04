"""Tests for the DOCX extractor: exact text on generated files, units, errors, streaming."""

from __future__ import annotations

import re
import tracemalloc
import zipfile
from pathlib import Path

import pytest

from docsearch.common.errors import CorruptFileError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import builtin_registry, docx_text
from docsearch.extractors.docx import DocxExtractor
from docsearch.scanning.sniff import sniff
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.truth import iter_truth, normalize_for_compare, read_truth

SET_COUNT = 6
PLAIN, TABLE, TEXTBOX, HEADERS, SECTIONS, LONG = range(SET_COUNT)
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DOCUMENT_PREFIX = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{NS_W}"><w:body>'
DOCUMENT_SUFFIX = "</w:body></w:document>"
MAX_UNIT = 4000
MEGABYTE = 1024 * 1024


@pytest.fixture(scope="module")
def docx_set(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("docx_set") / "set"
    generate_docx_set(out, count=SET_COUNT, seed=1)
    return out


def _doc(docx_set: Path, index: int) -> Path:
    matches = sorted(docx_set.glob(f"{index:02d}_*.docx"))
    assert len(matches) == 1
    return matches[0]


def _pages(path: Path) -> list[ExtractedPage]:
    return list(DocxExtractor().iter_pages(path))


def _text_lines(path: Path, index: int = 0) -> list[str]:
    text = _pages(path)[index].text
    assert text is not None
    return text.split("\n")


def _docx_with(path: Path, document_xml: str, parts: dict[str, str] | None = None) -> Path:
    """Write a ZIP package with ``word/document.xml`` and optional extra parts."""
    members = {"word/document.xml": document_xml, **(parts or {})}
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text.encode("utf-8"))
    return path


def _body_document(body: str) -> str:
    return DOCUMENT_PREFIX + body + DOCUMENT_SUFFIX


def _para(text: str) -> str:
    return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def _delete_texts(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    return re.findall(r"<w:delText[^>]*>([^<]*)</w:delText>", xml)


def test_exact_text_matches_truth(docx_set: Path) -> None:
    files = 0
    units = 0
    mismatches: list[str] = []
    for doc, truth in iter_truth(docx_set):
        files += 1
        pages = _pages(doc)
        assert [page.number for page in pages] == [unit.number for unit in truth.units]
        for page, unit in zip(pages, truth.units, strict=True):
            units += 1
            if normalize_for_compare(page.text or "") != normalize_for_compare(unit.text):
                mismatches.append(f"{doc.name} unit {unit.number}")
    assert mismatches == []
    assert (files, units) == (SET_COUNT, 10)


def test_units_are_sections_with_dense_numbers(docx_set: Path) -> None:
    pages = _pages(_doc(docx_set, SECTIONS))

    assert [page.number for page in pages] == [1, 2, 3]
    for page in pages:
        assert page.source is TextSource.TEXT
        assert page.needs_ocr is False
        assert page.legacy_font is False
    for number, page in enumerate(pages, start=1):
        assert (page.text or "").startswith(f"Mục {number}, đoạn một")


def test_long_section_is_split(docx_set: Path) -> None:
    path = _doc(docx_set, LONG)
    pages = _pages(path)
    parts = [page.text or "" for page in pages]

    assert len(parts) == 3
    assert all(len(part) <= MAX_UNIT for part in parts)
    assert parts[0].startswith("Phụ lục dài\n")
    original = "\n".join(unit.text for unit in read_truth(path).units)
    assert "\n".join(parts) == original
    assert sum(len(part) for part in parts) > 2 * MAX_UNIT


def test_long_line_is_cut_at_space_or_hard_cut() -> None:
    spaced = "ab " * 3000
    hard = "x" * 9000

    spaced_parts = list(docx_text.split_long(spaced))
    hard_parts = list(docx_text.split_long(hard))

    assert "".join(spaced_parts) == spaced
    assert all(len(part) <= MAX_UNIT for part in spaced_parts)
    assert spaced_parts[0].endswith(" ")
    assert [len(part) for part in hard_parts] == [4000, 4000, 1000]


def test_table_is_one_line_per_row(docx_set: Path) -> None:
    lines = _text_lines(_doc(docx_set, TABLE))

    assert any(line.startswith("STT\tTên hàng\tThành tiền") for line in lines)
    assert any(line.startswith("2\t\t") for line in lines)
    assert any(line.startswith("\tTổng cộng\t") for line in lines)
    assert not any(line.strip("\t") == "" for line in lines)


def test_text_box_is_read_after_its_paragraph(docx_set: Path) -> None:
    lines = _text_lines(_doc(docx_set, TEXTBOX))

    holder = lines.index("Đoạn có hộp văn bản:")
    assert lines[holder + 1].startswith("Hộp thông tin: ")
    assert lines[holder + 2].startswith("MST: ")
    assert lines[holder + 3] == "Dòng sau hộp văn bản."


def test_text_box_is_not_duplicated_from_fallback(docx_set: Path) -> None:
    text = _pages(_doc(docx_set, TEXTBOX))[0].text or ""

    assert text.count("Hộp thông tin: ") == 1
    assert text.count("MST: ") == 1


def test_header_and_footer_follow_the_body_in_unit_one(docx_set: Path) -> None:
    lines = _text_lines(_doc(docx_set, HEADERS))

    assert lines[0].startswith("Công ty ")
    assert lines[-5].startswith("Trang 1/1 - Tài liệu mẫu")
    assert lines[-4].endswith(" - Báo cáo nội bộ")


def test_footnotes_then_endnotes_end_the_last_unit(docx_set: Path) -> None:
    lines = _text_lines(_doc(docx_set, HEADERS))

    assert lines[-3].startswith("Chú thích một: ")
    assert lines[-2].startswith("Chú thích hai: ")
    assert lines[-1].startswith("Ghi chú cuối: ")
    assert len(_pages(_doc(docx_set, HEADERS))) == 1


def test_deleted_text_and_field_codes_are_ignored(docx_set: Path) -> None:
    path = _doc(docx_set, PLAIN)
    text = _pages(path)[0].text or ""
    deleted = _delete_texts(path)

    assert deleted
    for removed in deleted:
        assert removed not in text
    assert "PAGE" not in text
    assert "Trang 1" in text.split("\n")


def test_empty_document_yields_one_empty_unit(tmp_path: Path) -> None:
    path = _docx_with(tmp_path / "empty.docx", _body_document("<w:sectPr/>"))

    pages = _pages(path)

    assert [(page.number, page.text) for page in pages] == [(1, "")]


def test_empty_sections_are_skipped_and_do_not_take_a_number(tmp_path: Path) -> None:
    section_end = "<w:p><w:pPr><w:sectPr/></w:pPr>"
    body = (
        f'{section_end}<w:r><w:t xml:space="preserve">Alpha</w:t></w:r></w:p>'
        + f"{section_end}</w:p>"
        + _para("Beta")
    )
    path = _docx_with(tmp_path / "gaps.docx", _body_document(body))

    assert [(page.number, page.text) for page in _pages(path)] == [(1, "Alpha"), (2, "Beta")]


def test_corrupt_zip_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.docx"
    path.write_bytes(b"this is not a zip archive at all")

    with pytest.raises(CorruptFileError) as info:
        _pages(path)

    assert info.value.message == "DOCX cannot be read"
    assert info.value.path == path


def test_missing_document_xml_raises(tmp_path: Path) -> None:
    path = tmp_path / "no_body.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/styles.xml", "<w:styles/>")

    with pytest.raises(CorruptFileError) as info:
        _pages(path)

    assert info.value.message == "DOCX has no document part"
    assert info.value.path == path


def test_bad_xml_raises(tmp_path: Path) -> None:
    path = _docx_with(tmp_path / "bad_xml.docx", DOCUMENT_PREFIX + _para("Gamma"))

    with pytest.raises(CorruptFileError) as info:
        _pages(path)

    assert info.value.message == "DOCX cannot be read"


def test_oversized_document_part_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _docx_with(tmp_path / "big.docx", _body_document(_para("Delta")))
    monkeypatch.setattr(docx_text, "MAX_PART_BYTES", 10)

    with pytest.raises(CorruptFileError) as info:
        _pages(path)

    assert info.value.message == "DOCX part is too large"


def test_fake_extension_is_not_docx(tmp_path: Path) -> None:
    path = tmp_path / "renamed.docx"
    path.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n")
    kind = sniff(path).kind

    assert kind is FileKind.PDF
    assert DocxExtractor().can_handle(path, kind) is False


def test_registry_resolves_docx(docx_set: Path) -> None:
    resolved = builtin_registry().resolve(_doc(docx_set, PLAIN), FileKind.DOCX)

    assert isinstance(resolved, DocxExtractor)
    assert resolved.unit_label == "section"


def test_generator_is_deterministic(tmp_path: Path) -> None:
    first = generate_docx_set(tmp_path / "a", count=SET_COUNT, seed=7)
    second = generate_docx_set(tmp_path / "b", count=SET_COUNT, seed=7)

    assert [p.name for p in first] == [p.name for p in second]
    for left, right in zip(first, second, strict=True):
        left_truth = left.with_name(left.name + ".truth.json")
        right_truth = right.with_name(right.name + ".truth.json")
        assert left_truth.read_bytes() == right_truth.read_bytes()


@pytest.mark.slow
def test_streams_large_document(tmp_path: Path) -> None:
    paragraphs = "".join(
        _para(f"Dòng số {number:05d} của tài liệu mẫu.") for number in range(60_000)
    )
    path = _docx_with(tmp_path / "large.docx", _body_document(paragraphs))
    extractor = DocxExtractor()

    tracemalloc.start()
    try:
        lines = 0
        pages = 0
        for page in extractor.iter_pages(path):
            pages += 1
            lines += (page.text or "").count("\n") + 1
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert lines == 60_000
    assert pages > 1
    assert peak < 60 * MEGABYTE


def _legacy_run(font: str, text: str) -> str:
    return (
        f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/></w:rPr>'
        f'<w:t xml:space="preserve">{text}</w:t></w:r>'
    )


def test_tcvn3_font_run_is_decoded_and_flagged(tmp_path: Path) -> None:
    body = f"<w:p>{_legacy_run('.VnTime', 'Hîp ®ång')}</w:p>"
    page = _pages(_docx_with(tmp_path / "tcvn3.docx", _body_document(body)))[0]
    assert page.text == "Hợp đồng"
    assert page.legacy_font is True


def test_vni_font_run_is_decoded_and_only_that_run(tmp_path: Path) -> None:
    runs = _legacy_run("Arial", "Số: ") + _legacy_run("VNI-Times", "Hôïp ñoàng")
    page = _pages(_docx_with(tmp_path / "vni.docx", _body_document(f"<w:p>{runs}</w:p>")))[0]
    assert page.text == "Số: Hợp đồng"
    assert page.legacy_font is True


def test_legacy_font_run_with_unicode_text_is_not_decoded(tmp_path: Path) -> None:
    body = f"<w:p>{_legacy_run('.VnTime', 'Hợp đồng thuê nhà')}</w:p>"
    page = _pages(_docx_with(tmp_path / "unicode.docx", _body_document(body)))[0]
    assert page.text == "Hợp đồng thuê nhà"
    assert page.legacy_font is False
