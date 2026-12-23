"""Owner's field check sheet (M15-T03): round trip, text cells, layout, errors, no overwrite.

All data is fictional. The real-data test only looks for ``fields.xlsx`` in the owner's folder.
Reading rules are in ``test_field_sheet_read``; shared helpers are in ``field_sheet_support``.
"""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

from docsearch.accuracy.field_eval import same_value
from docsearch.accuracy.field_sheet import FieldSheetError, SheetDocument, read_sheet, write_sheet
from docsearch.accuracy.field_sheet_model import MAX_CELL_CHARS
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentType,
    FieldLevel,
    ReadField,
    RecordSource,
    TextSpan,
)
from tests.accuracy.field_sheet_support import (
    FILE,
    NAMES,
    OTHER_FILE,
    expected_of,
    filled_record,
    find_row,
    read_one,
    set_document,
    set_field,
    sheet_with_docs,
)
from tests.accuracy.field_support import read, record
from tests.accuracy.golden_support import REAL_ENV


def test_round_trip_reads_the_marked_fields(tmp_path: Path) -> None:
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, filled_record()))
    set_document(target, FILE, "contract", "yes")
    for name in ("contract_number", "party_tax_code", "party_name", "contract_value"):
        set_field(target, FILE, name, right="yes")
    set_field(target, FILE, "currency", right="yes")
    set_field(target, FILE, "signing_date", right="no", correct="12/03/2026")
    fields = read_one(target)
    assert fields == {
        ("contract_number", 0): "HD-2026-001",
        ("party_tax_code", 0): "0100000001",
        ("party_name", 0): "=Công ty Ví Dụ",
        ("contract_value", 0): Decimal("1250000"),
        ("currency", 0): "VND",
        ("signing_date", 0): date(2026, 3, 12),
    }
    assert expected_of(target).group == "real"


def test_leading_zero_of_a_tax_code_is_kept(tmp_path: Path) -> None:
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, filled_record()))
    workbook = load_workbook(target)
    sheet = workbook["Fields"]
    cell = sheet.cell(row=find_row(sheet, FILE, "party_tax_code", 0), column=6)
    assert cell.value == "0100000001"
    assert cell.number_format == "@"
    assert cell.data_type == "s"


def test_formula_like_text_stays_text(tmp_path: Path) -> None:
    items = (
        read("party_name", "=SUM(A1)", 0),
        read("party_name", "+84 Bên A", 1),
        read("party_role", "-Bên B", 0),
        read("party_role", "@Bên C", 1),
    )
    target = sheet_with_docs(
        tmp_path, SheetDocument(FILE, RecordSource.TEXT, record(DocumentType.CONTRACT, *items))
    )
    sheet = load_workbook(target)["Fields"]
    for item in items:
        cell = sheet.cell(row=find_row(sheet, FILE, item.read.name, item.read.index), column=6)
        assert cell.value == item.read.value
        assert cell.data_type == "s"


def test_no_overwrite(tmp_path: Path) -> None:
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, None))
    before = target.read_bytes()
    with pytest.raises(FieldSheetError):
        write_sheet(target, [SheetDocument(FILE, RecordSource.TEXT, None)], NAMES)
    assert target.read_bytes() == before


def test_sheets_and_headers(tmp_path: Path) -> None:
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, None))
    workbook = load_workbook(target)
    assert workbook.sheetnames == ["Documents", "Fields", "Help"]
    documents = workbook["Documents"]
    assert [documents.cell(row=1, column=c).value for c in range(1, 5)] == [
        "File",
        "Source",
        "Type",
        "Checked",
    ]
    fields = workbook["Fields"]
    assert [fields.cell(row=1, column=c).value for c in range(1, 9)] == [
        "File",
        "Field",
        "Index",
        "Page",
        "As written",
        "Read value",
        "Right?",
        "Correct value",
    ]
    assert workbook["Help"]["A1"].value


def test_party_rows_and_names_are_written(tmp_path: Path) -> None:
    target = sheet_with_docs(tmp_path, SheetDocument(FILE, RecordSource.TEXT, None))
    sheet = load_workbook(target)["Fields"]
    rows = {
        (sheet.cell(row=r, column=2).value, str(sheet.cell(row=r, column=3).value))
        for r in range(2, sheet.max_row + 1)
    }
    assert ("party_name", "1") in rows
    assert ("contract_number", "0") in rows
    assert ("party_tax_code", "1") in rows


def test_control_characters_are_written_as_spaces(tmp_path: Path) -> None:
    original = "Công\x02 ty\x0c Ví"
    target = sheet_with_docs(
        tmp_path,
        SheetDocument(
            FILE, RecordSource.TEXT, record(DocumentType.CONTRACT, read("party_name", original))
        ),
    )
    sheet = load_workbook(target)["Fields"]
    cell = sheet.cell(row=find_row(sheet, FILE, "party_name", 0), column=6)
    assert cell.value == "Công  ty  Ví"
    set_document(target, FILE, "contract", "yes")
    set_field(target, FILE, "party_name", right="yes")
    assert same_value("party_name", expected_of(target).fields[0].value, original)


def test_as_written_is_cut_to_the_cell_limit(tmp_path: Path) -> None:
    long_raw = "A" * (MAX_CELL_CHARS + 500)
    item = DocumentField(
        read=ReadField(
            name="party_name",
            raw=long_raw,
            value="Công ty",
            page=1,
            level=FieldLevel.SURE,
            span=TextSpan(0, len(long_raw)),
        )
    )
    target = sheet_with_docs(
        tmp_path, SheetDocument(FILE, RecordSource.TEXT, record(DocumentType.CONTRACT, item))
    )
    sheet = load_workbook(target)["Fields"]
    cell = sheet.cell(row=find_row(sheet, FILE, "party_name", 0), column=5)
    assert len(cell.value) == MAX_CELL_CHARS


def test_read_value_too_long_names_only_the_field(tmp_path: Path) -> None:
    secret = "B" * (MAX_CELL_CHARS + 1)
    with pytest.raises(FieldSheetError) as caught:
        sheet_with_docs(
            tmp_path,
            SheetDocument(
                FILE, RecordSource.TEXT, record(DocumentType.CONTRACT, read("party_name", secret))
            ),
        )
    message = str(caught.value)
    assert "party_name" in message
    assert "BBBB" not in message
    assert not (tmp_path / "fields.xlsx").exists()


def test_sheet_layout_freezes_headers_and_wraps_passages(tmp_path: Path) -> None:
    target = sheet_with_docs(
        tmp_path,
        SheetDocument(FILE, RecordSource.TEXT, None),
        SheetDocument(OTHER_FILE, RecordSource.SCAN, None),
    )
    workbook = load_workbook(target)
    assert workbook["Documents"].freeze_panes == "A2"
    assert workbook["Fields"].freeze_panes == "A2"
    fields = workbook["Fields"]
    assert fields.column_dimensions["E"].width > 20
    assert fields["E2"].alignment.wrap_text is True
    assert fields["H2"].alignment.wrap_text is True


def test_dropdowns_cover_every_written_row(tmp_path: Path) -> None:
    target = sheet_with_docs(
        tmp_path,
        SheetDocument(FILE, RecordSource.TEXT, None),
        SheetDocument(OTHER_FILE, RecordSource.SCAN, None),
    )
    workbook = load_workbook(target)
    documents = workbook["Documents"]
    fields = workbook["Fields"]
    last_document = documents.max_row
    last_field = fields.max_row
    checks = (
        (documents, "C", '"contract,invoice,other"', last_document),
        (documents, "D", '"yes,no"', last_document),
        (fields, "G", '"yes,no"', last_field),
    )
    for sheet, column, options, last in checks:
        covering = [dv for dv in sheet.data_validations.dataValidation if dv.formula1 == options]
        assert covering, f"no dropdown {options} on {column}"
        ranges = [dv.sqref for dv in covering]
        assert any(f"{column}2" in rng and f"{column}{last}" in rng for rng in ranges)


@pytest.mark.real_data
def test_owner_sheet_has_checked_documents() -> None:
    root = os.environ.get(REAL_ENV)
    if not root:
        pytest.skip(f"{REAL_ENV} is not set; owner's samples are not available")
    path = Path(root) / "fields.xlsx"
    if not path.is_file():
        pytest.skip("fields.xlsx is not in the owner's folder yet")
    assert read_sheet(path)
