"""Tests for the XLSX extractor: exact text on generated workbooks, units, formats, errors.

Ground truth comes from the ``.truth.json`` sidecars written by ``docsearch_testkit.xlsx_gen``,
which computes the expected text from the rows it wrote (never from the extractor). Tests write
only under ``tmp_path``.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import tracemalloc
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest
from openpyxl import Workbook

import docsearch.extractors.xlsx as xlsx_module
from docsearch.common.errors import CorruptFileError, EncryptedFileError
from docsearch.common.fs import open_readonly
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import builtin_registry, docx_text
from docsearch.extractors.pdf import PdfExtractor
from docsearch.extractors.xlsx import XlsxExtractor, cell_text
from docsearch.scanning.sniff import sniff
from docsearch_testkit.truth import iter_truth, normalize_for_compare, read_truth
from docsearch_testkit.xlsx_gen import generate_xlsx_set

MAX_UNIT = docx_text.MAX_UNIT_CHARS
MEGABYTE = 1024 * 1024
MONEY = "01_so_quy.xlsx"
LONG = "02_danh_sach_dai.xlsx"
FORMULA = "03_cong_thuc.xlsx"
LONG_ROWS = 60_000
OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")


@pytest.fixture(scope="module")
def xlsx_set(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("xlsx_set") / "set"
    generate_xlsx_set(out, seed=1)
    return out


def _book(xlsx_set: Path, name: str) -> Path:
    return xlsx_set / name


def _pages(path: Path) -> list[ExtractedPage]:
    return list(XlsxExtractor().iter_pages(path))


def _write_book(path: Path, sheets: Sequence[tuple[str, Sequence[Sequence[object]]]]) -> Path:
    book = Workbook()
    book.remove(book.worksheets[0])
    for title, rows in sheets:
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    book.save(path)
    return path


def test_exact_text_matches_truth(xlsx_set: Path) -> None:
    files = 0
    units = 0
    mismatches: list[str] = []
    for doc, truth in iter_truth(xlsx_set):
        files += 1
        pages = _pages(doc)
        assert [page.number for page in pages] == [unit.number for unit in truth.units]
        for page, unit in zip(pages, truth.units, strict=True):
            units += 1
            if normalize_for_compare(page.text or "") != normalize_for_compare(unit.text):
                mismatches.append(f"{doc.name} unit {unit.number}")
    assert mismatches == []
    assert (files, units) == (3, 13)


def test_units_are_visible_sheets_with_dense_numbers(xlsx_set: Path) -> None:
    pages = _pages(_book(xlsx_set, MONEY))

    assert [page.number for page in pages] == [1, 2]
    assert (pages[0].text or "").startswith("Sổ quỹ tháng ba\n")
    assert (pages[1].text or "").startswith("Chi tiết\n")
    for page in pages:
        assert page.source is TextSource.TEXT
        assert page.needs_ocr is False
        assert page.legacy_font is False


def test_hidden_very_hidden_and_empty_sheets_are_skipped(xlsx_set: Path) -> None:
    text = "\n".join(page.text or "" for page in _pages(_book(xlsx_set, MONEY)))

    assert "bí mật ẩn" not in text
    assert "Ẩn\n" not in text
    assert "Rất ẩn" not in text
    assert "Trống" not in text


def test_empty_sheet_takes_no_number(tmp_path: Path) -> None:
    path = _write_book(
        tmp_path / "gaps.xlsx",
        [("Alpha", [["Dòng một"]]), ("Trống", []), ("Beta", [["Dòng hai"]])],
    )

    assert [(page.number, page.text) for page in _pages(path)] == [
        (1, "Alpha\nDòng một"),
        (2, "Beta\nDòng hai"),
    ]


def test_error_and_formula_cells_are_skipped(xlsx_set: Path) -> None:
    money = _pages(_book(xlsx_set, MONEY))[0].text or ""
    formula = _pages(_book(xlsx_set, FORMULA))[0].text or ""

    assert "#N/A" not in money
    assert "=SUM" not in money
    assert "=A2*2" not in formula
    assert "Cột B" in formula.split("\n")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, "TRUE"),
        (False, "FALSE"),
        (1250000, "1250000"),
        (1500000.0, "1500000"),
        (2.5, "2.5"),
        (0.075, "0.075"),
        (dt.datetime(2024, 3, 5), "05/03/2024"),
        (dt.datetime(2024, 3, 12, 14, 45), "12/03/2024 14:45"),
        (dt.date(2024, 11, 20), "20/11/2024"),
        (dt.time(9, 30, 15), "09:30:15"),
        ("#N/A", None),
        ("#DIV/0!", None),
        (None, None),
        ("   ", None),
        ("Đại lý Mẫu   ", "Đại lý Mẫu"),
        (" lead kept", " lead kept"),
        (math.nan, None),
    ],
)
def test_cell_format_table(value: object, expected: str | None) -> None:
    assert cell_text(value) == expected


def test_long_sheet_splits_into_units_that_rejoin(xlsx_set: Path) -> None:
    truth = read_truth(_book(xlsx_set, LONG))
    parts = [page.text or "" for page in _pages(_book(xlsx_set, LONG))]

    assert len(parts) == len(truth.units) > 2
    assert all(len(part) <= MAX_UNIT for part in parts)
    assert "\n".join(parts) == "\n".join(unit.text for unit in truth.units)
    assert parts[0].startswith("Danh sách dài\n")
    assert parts[1].startswith("Dòng ")


def test_split_units_use_the_docx_splitter(tmp_path: Path) -> None:
    rows = [[f"Dòng {number:05d} " + "x" * 30] for number in range(300)]
    path = _write_book(tmp_path / "split.xlsx", [("Dài", rows)])

    parts = [page.text or "" for page in _pages(path)]
    expected = list(docx_text.split_long("Dài\n" + "\n".join(row[0] for row in rows)))

    assert parts == expected
    assert len(parts) > 1


def test_corrupt_package_raises(xlsx_set: Path, tmp_path: Path) -> None:
    broken = tmp_path / "broken.xlsx"
    data = _book(xlsx_set, MONEY).read_bytes()
    broken.write_bytes(data[: len(data) // 2])

    with pytest.raises(CorruptFileError) as info:
        _pages(broken)

    assert info.value.message == "XLSX cannot be read"
    assert info.value.path == broken


def test_bad_workbook_xml_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad_xml.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook><sheets>")

    with pytest.raises(CorruptFileError) as info:
        _pages(path)

    assert info.value.message == "XLSX cannot be read"


def test_error_messages_never_contain_cell_text(xlsx_set: Path, tmp_path: Path) -> None:
    broken = tmp_path / "text_free.xlsx"
    data = _book(xlsx_set, MONEY).read_bytes()
    broken.write_bytes(data[: len(data) // 3])

    with pytest.raises(CorruptFileError) as info:
        _pages(broken)

    rendered = str(info.value)
    assert "Sổ quỹ" not in rendered
    assert "Thu tiền" not in rendered


def test_password_protected_container_raises(tmp_path: Path) -> None:
    path = tmp_path / "locked.xlsx"
    path.write_bytes(OLE2_MAGIC + bytes(512))

    with pytest.raises(EncryptedFileError) as info:
        _pages(path)

    assert info.value.path == path


def test_pdf_with_xlsx_name_is_not_routed_here(tmp_path: Path) -> None:
    path = tmp_path / "renamed.xlsx"
    path.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n")
    kind = sniff(path).kind

    assert kind is FileKind.PDF
    assert XlsxExtractor().can_handle(path, kind) is False
    assert isinstance(builtin_registry().resolve(path, kind), PdfExtractor)


def test_registry_resolves_xlsx(xlsx_set: Path) -> None:
    path = _book(xlsx_set, MONEY)
    resolved = builtin_registry().resolve(path, sniff(path).kind)

    assert isinstance(resolved, XlsxExtractor)
    assert resolved.unit_label == "sheet"


def test_only_reads_the_original(xlsx_set: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _book(xlsx_set, MONEY)
    before = path.read_bytes()
    opened: list[Path] = []
    real_open = open_readonly

    def spy(target: Path) -> object:
        opened.append(target)
        return real_open(target)

    monkeypatch.setattr(xlsx_module, "open_readonly", spy)
    assert _pages(path)

    assert opened == [path]
    assert path.read_bytes() == before
    path.replace(path.with_name(path.name + ".moved"))
    path.with_name(path.name + ".moved").replace(path)


def test_sheet_over_cell_limit_stops_with_reason_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rows = [["ô một", "ô hai"] for _ in range(5)]
    path = _write_book(tmp_path / "capped.xlsx", [("Giới hạn", rows)])
    monkeypatch.setattr(xlsx_module, "MAX_CELLS_PER_SHEET", 6)

    with caplog.at_level(logging.WARNING, logger="docsearch.extractors.xlsx"):
        pages = _pages(path)

    assert [page.text for page in pages] == ["Giới hạn\n" + "ô một\tô hai\n" * 2 + "ô một\tô hai"]
    assert [record.getMessage() for record in caplog.records] == [f"sheet_truncated: {path}"]


def test_sheet_with_far_cells_streams(tmp_path: Path) -> None:
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "Xa"
    sheet["A1"] = "Ô đầu"
    sheet["A1000000"] = "Ô cuối"
    path = tmp_path / "far.xlsx"
    book.save(path)

    assert [page.text for page in _pages(path)] == ["Xa\nÔ đầu\nÔ cuối"]


@pytest.mark.slow
def test_streams_large_sheet(tmp_path: Path) -> None:
    path = tmp_path / "large.xlsx"
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    for number in range(1, LONG_ROWS + 1):
        sheet.append([f"Dòng {number:05d}", number, "ghi chú mẫu"])
    book.save(path)
    extractor = XlsxExtractor()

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

    assert lines == LONG_ROWS + 1
    assert pages > 1
    assert peak < 50 * MEGABYTE


def test_generator_is_deterministic(tmp_path: Path) -> None:
    first = generate_xlsx_set(tmp_path / "a", seed=7)
    second = generate_xlsx_set(tmp_path / "b", seed=7)

    assert [p.name for p in first] == [p.name for p in second]
    for left, right in zip(first, second, strict=True):
        left_truth = left.with_name(left.name + ".truth.json")
        right_truth = right.with_name(right.name + ".truth.json")
        assert left_truth.read_bytes() == right_truth.read_bytes()
