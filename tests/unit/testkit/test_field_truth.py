"""Tests of the fields sidecar (M15-T02): round trip of each value kind, NFC, sorted iteration."""

from __future__ import annotations

import unicodedata
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch_testkit.field_truth import (
    CONTRACT_VALUE,
    PARTY_NAME,
    SIGNING_DATE,
    FieldTruth,
    Split,
    TruthField,
    fields_path,
    iter_fields,
    read_fields,
    write_fields,
)


def _truth(file: str = "sale_00.pdf") -> FieldTruth:
    return FieldTruth(
        file=file,
        doc_type=DocumentType.CONTRACT,
        family="sale",
        split=Split.TUNING,
        source=RecordSource.TEXT,
        fields=(
            TruthField(PARTY_NAME, "Công ty Mẫu Thử", "Công ty Mẫu Thử", page=1),
            TruthField(SIGNING_DATE, date(2026, 3, 5), "ngày 05 tháng 3 năm 2026", page=1),
            TruthField(CONTRACT_VALUE, Decimal("12500.00"), "USD 12,500.00", page=2, index=0),
        ),
    )


def _doc(root: Path, relative: str) -> Path:
    doc = root / relative
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_bytes(b"%PDF-1.4 placeholder")
    return doc


def test_round_trip_keeps_each_value_type(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "tuning/sale_00.pdf")
    truth = _truth()
    write_fields(doc, truth)
    back = read_fields(doc)
    assert back == truth
    values = {item.name: item.value for item in back.fields}
    assert type(values[PARTY_NAME]) is str
    assert type(values[SIGNING_DATE]) is date
    assert values[SIGNING_DATE] == date(2026, 3, 5)
    amount = values[CONTRACT_VALUE]
    assert type(amount) is Decimal
    assert str(amount) == "12500.00"


def test_json_keeps_decimals_and_dates_as_strings(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "sale_00.pdf")
    write_fields(doc, _truth("sale_00.pdf"))
    text = fields_path(doc).read_text(encoding="utf-8")
    assert '"value": "12500.00"' in text
    assert '"value": "2026-03-05"' in text
    assert '"kind": "decimal"' in text
    assert '"kind": "date"' in text
    assert '"kind": "text"' in text


def test_file_is_nfc_lf_with_final_newline(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "sale_00.pdf")
    decomposed = unicodedata.normalize("NFD", "Nguyễn Thị Đào")
    truth = FieldTruth(
        file="sale_00.pdf",
        doc_type=DocumentType.CONTRACT,
        family="sale",
        split=Split.TUNING,
        source=RecordSource.WORD,
        fields=(TruthField(PARTY_NAME, decomposed, decomposed, page=1),),
    )
    write_fields(doc, truth)
    raw = fields_path(doc).read_bytes()
    text = raw.decode("utf-8")
    assert unicodedata.is_normalized("NFC", text)
    assert b"\r" not in raw
    assert raw.endswith(b"}\n")
    back = read_fields(doc)
    assert back.fields[0].value == unicodedata.normalize("NFC", decomposed)


def test_sidecar_keys_are_sorted(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "sale_00.pdf")
    write_fields(doc, _truth("sale_00.pdf"))
    text = fields_path(doc).read_text(encoding="utf-8")
    assert text.index('"doc_type"') < text.index('"family"') < text.index('"fields"')


def test_non_contract_has_no_fields_and_round_trips(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "letter_00.pdf")
    truth = FieldTruth(
        file="letter_00.pdf",
        doc_type=None,
        family="letter",
        split=Split.TUNING,
        source=RecordSource.TEXT,
        fields=(),
    )
    write_fields(doc, truth)
    assert read_fields(doc) == truth


def test_iter_fields_is_sorted_by_path(tmp_path: Path) -> None:
    for relative in ("b/z.pdf", "a/y.pdf", "a/x.pdf"):
        write_fields(_doc(tmp_path, relative), _truth(relative))
    found = [path.relative_to(tmp_path).as_posix() for path, _truth_item in iter_fields(tmp_path)]
    assert found == ["a/x.pdf", "a/y.pdf", "b/z.pdf"]


def test_wrong_value_type_for_a_name_is_refused() -> None:
    with pytest.raises(ValueError, match="wrong type"):
        TruthField(SIGNING_DATE, "2026-03-05", "05/03/2026", page=1)
    with pytest.raises(ValueError, match="must be text, a date or a Decimal"):
        TruthField(CONTRACT_VALUE, 12.5, "12.5", page=1)
    with pytest.raises(ValueError, match="not a datetime"):
        TruthField(PARTY_NAME, datetime(2026, 3, 5, tzinfo=UTC), "x", page=1)
    with pytest.raises(ValueError, match="wrong type"):
        TruthField(CONTRACT_VALUE, "1250", "1250", page=1)


def test_unknown_name_and_bad_page_are_refused() -> None:
    with pytest.raises(ValueError, match="unknown field name"):
        TruthField("invoice_total", Decimal("1"), "1", page=1)
    with pytest.raises(ValueError, match="page"):
        TruthField(PARTY_NAME, "A", "A", page=0)
    with pytest.raises(ValueError, match="blank"):
        TruthField(PARTY_NAME, "A", "  ", page=1)


def test_field_without_document_type_is_refused() -> None:
    with pytest.raises(ValueError, match="no fields"):
        FieldTruth(
            file="letter_00.pdf",
            doc_type=None,
            family="letter",
            split=Split.TUNING,
            source=RecordSource.TEXT,
            fields=(TruthField(PARTY_NAME, "A", "A", page=1),),
        )
