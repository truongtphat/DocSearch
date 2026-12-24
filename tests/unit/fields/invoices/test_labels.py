"""Every label form of the field table, beside its value and above it, on a full page (M15-T13).

Each case replaces the sample page's row of one field with the label form: "Label: value" on one
line, or the label on a line with the value below it (a party name below its "Tên …" label). The
other fields of the page must still read their values, so a form is tested together with the
whole invoice, not alone. Currency has no row of its own: its line is added below the page.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from docsearch.fields.invoices import labels as lab
from tests.unit.fields.invoices.page_builder import (
    SAMPLE_FIELD_ROWS,
    SAMPLE_INVOICE,
    SAMPLE_VALUES,
    Row,
    document_of,
    fields_of,
)

WORDS = "Một trăm mười nghìn đồng chẵn"
SELLER = "Công ty TNHH Mẫu Một"
BUYER = "Công ty TNHH Mẫu Hai"
PARTY_FIELDS: frozenset[str] = frozenset({"seller_name", "buyer_name"})

# (labels, the field they name, the value written after them, the value the field must give)
FORMS: list[tuple[tuple[str, ...], str, str, object]] = [
    (lab.FORM_LABELS, "invoice_form", "1", "1"),
    (lab.SERIAL_LABELS, "invoice_serial", "C26TLM", "C26TLM"),
    (lab.ENGLISH_SERIAL_LABELS, "invoice_serial", "C26TLM", "C26TLM"),
    (lab.NUMBER_LABELS, "invoice_number", "00000032", "00000032"),
    (lab.ENGLISH_NUMBER_LABELS, "invoice_number", "00000032", "00000032"),
    (lab.DATE_LABELS, "issue_date", "01/04/2026", date(2026, 4, 1)),
    (lab.SELLER_LABELS, "seller_name", SELLER, SELLER),
    (lab.BUYER_LABELS, "buyer_name", BUYER, BUYER),
    (lab.SUBTOTAL_LABELS, "subtotal", "100.000 đồng", Decimal("100000")),
    (lab.VAT_LABELS, "vat_total", "10.000 đồng", Decimal("10000")),
    (lab.TOTAL_LABELS, "total", "110.000 đồng", Decimal("110000")),
    (lab.WORDS_LABELS, "amount_in_words", WORDS, WORDS),
    (lab.TAX_LABELS, "seller_tax_code", "0101234567", "0101234567"),
    (lab.CURRENCY_LABELS, "currency", "VND", "VND"),
]


def _cases() -> list[tuple[str, str, str, str, object]]:
    """One case per (label, placement): the label, the placement, the field, value, expectation."""
    cases: list[tuple[str, str, str, str, object]] = []
    for labels, field, value, expected in FORMS:
        for label in labels:
            cases.append((label, "beside", field, value, expected))
            cases.append((label, "above", field, value, expected))
    return cases


def _case_rows(label: str, value: str, field: str, placement: str) -> list[Row]:
    """The rows that replace the field's row (currency: the rows added below the page)."""
    if field == "currency":
        return [[(f"{label}: {value}", 300)]]
    _row, x0 = SAMPLE_FIELD_ROWS[field]
    if placement == "beside":
        return [[(f"{label}: {value}", x0)]]
    if field in PARTY_FIELDS:
        return [[(f"{label}:", x0)], [(f"Tên đơn vị: {value}", x0)]]
    return [[(f"{label}:", x0)], [(value, x0)]]


def _full_page(label: str, value: str, field: str, placement: str) -> list[Row]:
    rows = [list(row) for row in SAMPLE_INVOICE[0]]
    case = _case_rows(label, value, field, placement)
    if field == "currency":
        return [*rows, *case]
    index, _x0 = SAMPLE_FIELD_ROWS[field]
    return [*rows[:index], *case, *rows[index + 1 :]]


@pytest.mark.parametrize(("label", "placement", "field", "value", "expected"), _cases())
def test_label_form_gives_its_field_on_the_full_page(
    label: str, placement: str, field: str, value: str, expected: object
) -> None:
    fields = fields_of(document_of(_full_page(label, value, field, placement)))
    assert field in fields, f"{label} ({placement}) gives no {field}"
    assert fields[field].value == expected, f"{label} ({placement})"
    for other, sample in SAMPLE_VALUES.items():
        if other == field:
            continue
        assert other in fields, f"{other} lost with {label} ({placement})"
        assert fields[other].value == sample, f"{other} changed with {label} ({placement})"
