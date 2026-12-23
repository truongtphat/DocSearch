"""Owner's field check sheet, reading rules (M15-T03): amounts, dates, bad cells, marks.

All data is fictional. Helpers are in ``field_sheet_support``.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.accuracy.field_sheet import FieldSheetError, SheetDocument, read_sheet
from docsearch.domain.document_fields import DocumentType, RecordSource
from tests.accuracy.field_sheet_support import (
    FILE,
    OTHER_FILE,
    expected_of,
    read_one,
    set_document,
    set_field,
    sheet_with_docs,
    single,
)


def test_unchecked_documents_are_ignored(tmp_path: Path) -> None:
    target = sheet_with_docs(
        tmp_path,
        SheetDocument(FILE, RecordSource.TEXT, None),
        SheetDocument(OTHER_FILE, RecordSource.SCAN, None),
    )
    set_field(target, OTHER_FILE, "contract_number", read_value="HD-X", right="no")
    set_field(target, OTHER_FILE, "signing_date", right="yes")
    set_document(target, FILE, "other", "yes")
    result = dict(read_sheet(target))
    assert set(result) == {FILE}
    assert result[FILE].doc_type is None
    assert result[FILE].fields == ()


@pytest.mark.parametrize(
    ("read_value", "right", "correct", "expected_value"),
    [
        ("1250000", "yes", None, Decimal("1250000")),
        ("1.250.000", "yes", None, Decimal("1250000")),
        ("1,250,000", "yes", None, Decimal("1250000")),
        ("12500.00", "yes", None, Decimal("12500.00")),
        ("1.250", "yes", None, Decimal("1250")),
        ("12.500,50", "yes", None, Decimal("12500.50")),
        ("1.25", "yes", None, Decimal("1.25")),
        ("5", "no", "7", Decimal("7")),
        ("5", "no", None, None),
        ("", "no", None, None),
        ("", None, None, None),
    ],
)
def test_amount_reading_rules_for_vnd(
    tmp_path: Path,
    read_value: str,
    right: str | None,
    correct: str | None,
    expected_value: Decimal | None,
) -> None:
    target = single(tmp_path, "VND")
    set_field(target, FILE, "contract_value", read_value=read_value, right=right, correct=correct)
    fields = read_one(target)
    if expected_value is None:
        assert ("contract_value", 0) not in fields
    else:
        assert fields[("contract_value", 0)] == expected_value


def test_ambiguous_amount_is_an_error_for_another_currency(tmp_path: Path) -> None:
    target = single(tmp_path, "USD")
    set_field(target, FILE, "contract_value", read_value="1.250", right="yes")
    with pytest.raises(FieldSheetError):
        read_sheet(target)


def test_ambiguous_amount_is_an_error_without_a_currency(tmp_path: Path) -> None:
    target = single(tmp_path, "VND")
    set_field(target, FILE, "currency", read_value="", right="no")
    set_field(target, FILE, "contract_value", correct="1,250")
    with pytest.raises(FieldSheetError):
        read_sheet(target)


@pytest.mark.parametrize(
    ("correct", "expected_value"),
    [
        ("12/03/2026", date(2026, 3, 12)),
        ("1/3/2026", date(2026, 3, 1)),
        ("2026-03-12", date(2026, 3, 12)),
    ],
)
def test_date_forms(tmp_path: Path, correct: str, expected_value: date) -> None:
    target = single(tmp_path)
    set_field(target, FILE, "signing_date", right="no", correct=correct)
    assert read_one(target)[("signing_date", 0)] == expected_value


@pytest.mark.parametrize(
    ("read_value", "right", "correct"),
    [
        ("12/03/2026", None, None),
        ("12/03/2026", "yes", "12/03/2026"),
        ("", "yes", None),
        ("12/03/2026", "maybe", None),
        ("", None, "31/02/2026"),
        ("", None, "SECRET-NOT-A-DATE"),
        ("", None, "1250.5.5"),
    ],
)
def test_bad_cells_raise_without_the_content(
    tmp_path: Path, read_value: str, right: str | None, correct: str | None
) -> None:
    target = single(tmp_path)
    set_field(target, FILE, "signing_date", read_value=read_value, right=right, correct=correct)
    with pytest.raises(FieldSheetError) as caught:
        read_sheet(target)
    message = str(caught.value)
    assert "SECRET" not in message
    assert "sheet Fields" in message
    assert "row " in message


def test_error_names_the_column(tmp_path: Path) -> None:
    target = single(tmp_path)
    set_field(target, FILE, "party_name", read_value="Công ty A", right=None)
    with pytest.raises(FieldSheetError, match="Right"):
        read_sheet(target)


def test_expected_document_types(tmp_path: Path) -> None:
    target = single(tmp_path)
    expected = expected_of(target)
    assert expected.doc_type is DocumentType.CONTRACT
    assert expected.source is RecordSource.TEXT
