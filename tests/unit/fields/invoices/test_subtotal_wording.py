"""Cause G of M15-T30: "Tổng tiền chưa có thuế GTGT" and a VAT line with its rate in brackets.

A VAT line with its rate in brackets ("Tiền thuế GTGT (10%)") is the VAT when it is the only VAT
line and subtotal + VAT = total. The subtotal wording "Tổng tiền chưa có thuế GTGT" and its
relatives are subtotal labels. Two rate lines are never a VAT by themselves.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.document_fields import FieldLevel
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
ITEM_HEAD: Row = [("STT Tên hàng hóa, dịch vụ", 56), ("Thành tiền", 484)]
ITEM: Row = [("1 Hàng hóa mẫu", 56), ("5 270 600", 484)]


def _totals(subtotal: str, vat: str, total: str) -> dict[str, object]:
    rows: list[Row] = [
        TITLE,
        ITEM_HEAD,
        ITEM,
        [(subtotal, 300), ("5.270.600", 484)],
        [(vat, 300), ("527.060", 492)],
        [("Tổng cộng tiền thanh toán", 300), (total, 484)],
    ]
    fields = fields_of(document_of(rows))
    return {name: item for name, item in fields.items()}


def test_total_before_vat_with_the_vat_wording_is_the_subtotal() -> None:
    fields = _totals("Tổng tiền chưa có thuế GTGT", "Tiền thuế GTGT (10%)", "5.797.660")
    assert fields["subtotal"].value == Decimal("5270600")
    assert fields["vat_total"].value == Decimal("527060")
    assert fields["vat_total"].level is FieldLevel.SURE


@pytest.mark.parametrize(
    "wording",
    ["Tổng tiền chưa thuế", "Tổng tiền trước thuế", "Tổng tiền chưa thuế GTGT"],
)
def test_other_wordings_of_the_subtotal_are_read(wording: str) -> None:
    fields = _totals(wording, "Tiền thuế GTGT (10%)", "5.797.660")
    assert fields["subtotal"].value == Decimal("5270600")


def test_rated_vat_line_that_does_not_add_up_is_no_vat() -> None:
    fields = _totals("Tổng tiền chưa có thuế GTGT", "Tiền thuế GTGT (10%)", "5.900.000")
    assert "vat_total" not in fields


def test_two_rated_vat_lines_give_no_vat() -> None:
    rows: list[Row] = [
        TITLE,
        ITEM_HEAD,
        ITEM,
        [("Tổng tiền chưa có thuế GTGT", 300), ("5.270.600", 484)],
        [("Tiền thuế GTGT (10%)", 300), ("500.000", 492)],
        [("Tiền thuế GTGT (8%)", 300), ("27.060", 492)],
        [("Tổng cộng tiền thanh toán", 300), ("5.797.660", 484)],
    ]
    fields = fields_of(document_of(rows))
    assert "vat_total" not in fields
