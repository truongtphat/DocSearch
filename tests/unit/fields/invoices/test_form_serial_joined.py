"""Cause A and B of M15-T30: a form and a serial under one label, and the short form label "Mẫu".

All texts are invented. The layouts are small hand-made pages, in wordings other than the tuning
families.
"""

from __future__ import annotations

import pytest

from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]


def _heading(*rows: Row) -> dict[str, object]:
    """The fields of a page that has the title and the given heading rows."""
    fields = fields_of(document_of([TITLE, *rows]))
    return {name: item.value for name, item in fields.items()}


@pytest.mark.parametrize(
    ("label", "joined", "form", "serial"),
    [
        ("Mẫu số - Ký hiệu:", "1C26TAA", "1", "C26TAA"),
        ("Ký hiệu mẫu số:", "2D26TBB", "2", "D26TBB"),
        ("Mẫu số - Ký hiệu", "1C26TCC", "1", "C26TCC"),
    ],
)
def test_form_and_serial_under_one_label_are_both_read(
    label: str, joined: str, form: str, serial: str
) -> None:
    fields = _heading([(f"{label} {joined}", 300)])
    assert fields.get("invoice_form") == form
    assert fields.get("invoice_serial") == serial


def test_one_label_with_a_value_that_is_neither_form_nor_serial_gives_nothing() -> None:
    fields = _heading([("Mẫu số - Ký hiệu: ABCDEF", 300)])
    assert "invoice_form" not in fields
    assert "invoice_serial" not in fields


def test_short_form_label_gives_the_form() -> None:
    fields = _heading([("Mẫu: 1", 300)], [("Ký hiệu: C26TDD", 300)])
    assert fields.get("invoice_form") == "1"


def test_short_form_label_gives_the_form_beside_a_serial_label() -> None:
    fields = _heading([("Mẫu: 2", 300)], [("Ký hiệu: E26TEE", 300)])
    assert fields.get("invoice_form") == "2"
    assert fields.get("invoice_serial") == "E26TEE"


def test_short_form_label_with_its_digit_beside_it_is_the_form() -> None:
    fields = _heading([("Mẫu:", 300), ("2", 360)])
    assert fields.get("invoice_form") == "2"


@pytest.mark.parametrize("text", ["Hàng mẫu: 7", "Lô Mẫu, Giả Lập: 1"])
def test_mau_inside_a_cell_is_no_form(text: str) -> None:
    fields = _heading([(text, 300)])
    assert "invoice_form" not in fields
