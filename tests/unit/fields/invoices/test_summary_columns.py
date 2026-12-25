"""Causes E and F of M15-T30: totals under column headings, and a summary by rate.

A heading row (``Tiền hàng | Tiền thuế GTGT | Thanh toán``, or ``Thuế suất | Tiền trước thuế |
Tiền thuế | Tổng tiền`` with a ``Cộng`` row) gives the totals only when each amount stands under
its own heading and subtotal + VAT = total. Otherwise the value is check or none. The columns of
the item table (``Thành tiền``, ``Tiền thuế``) are not totals.
"""

from __future__ import annotations

from decimal import Decimal

from docsearch.domain.document_fields import FieldLevel
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
ITEM_HEAD: Row = [("STT Tên hàng hóa, dịch vụ", 56), ("SL", 320), ("Thành tiền", 484)]
ITEM: Row = [("1 Hàng hóa mẫu", 56), ("3", 320), ("100 000", 484)]


def _page(*rows: Row) -> dict[str, object]:
    fields = fields_of(document_of([TITLE, ITEM_HEAD, ITEM, *rows]))
    return fields


def _values(*rows: Row) -> dict[str, object]:
    return {name: item.value for name, item in _page(*rows).items()}


def test_amounts_under_three_headings_are_the_subtotal_vat_and_total() -> None:
    fields = _page(
        [("Tiền hàng Tiền thuế GTGT", 340), ("Thanh toán", 493)],
        [("8 928 000", 335), ("691 250", 413), ("9 619 250 VND", 470)],
    )
    assert fields["subtotal"].value == Decimal("8928000")
    assert fields["vat_total"].value == Decimal("691250")
    assert fields["total"].value == Decimal("9619250")
    assert fields["total"].level is FieldLevel.SURE


def test_headings_in_their_own_cells_give_the_same_totals() -> None:
    values = _values(
        [("Tiền hàng", 300), ("Tiền thuế GTGT", 380), ("Thanh toán", 480)],
        [("1.000.000", 300), ("100.000", 380), ("1.100.000", 480)],
    )
    assert values["subtotal"] == Decimal("1000000")
    assert values["total"] == Decimal("1100000")


def test_headings_whose_amounts_do_not_add_up_are_not_sure() -> None:
    fields = _page(
        [("Tiền hàng Tiền thuế GTGT", 340), ("Thanh toán", 493)],
        [("8 928 000", 335), ("691 250", 413), ("9 700 000 VND", 470)],
    )
    for name in ("subtotal", "vat_total", "total"):
        if name in fields:
            assert fields[name].level is not FieldLevel.SURE


def test_summary_by_rate_with_a_cong_row_gives_the_totals() -> None:
    fields = _page(
        [("Thuế suất", 250), ("Tiền trước thuế", 324), ("Tiền thuế", 407), ("Tổng tiền", 487)],
        [("10%", 250), ("10.492.000", 339), ("1.049.200", 404)],
        [("Cộng", 250), ("14.494.000 1.369.360", 334), ("15.863.360 đ", 465)],
    )
    assert fields["subtotal"].value == Decimal("14494000")
    assert fields["vat_total"].value == Decimal("1369360")
    assert fields["total"].value == Decimal("15863360")
    assert fields["total"].level is FieldLevel.SURE


def test_summary_by_rate_with_thanh_tien_heading_and_two_rates() -> None:
    values = _values(
        [("Thuế suất", 250), ("Thành tiền", 324), ("Tiền thuế", 407), ("Tổng tiền", 487)],
        [("10%", 250), ("1.000.000", 339), ("100.000", 404)],
        [("8%", 250), ("500.000", 339), ("40.000", 404)],
        [("Cộng", 250), ("1.500.000 140.000", 334), ("1.640.000", 465)],
    )
    assert values["subtotal"] == Decimal("1500000")
    assert values["vat_total"] == Decimal("140000")
    assert values["total"] == Decimal("1640000")


def test_cong_row_whose_amounts_do_not_add_up_is_not_sure() -> None:
    fields = _page(
        [("Thuế suất", 250), ("Tiền trước thuế", 324), ("Tiền thuế", 407), ("Tổng tiền", 487)],
        [("Cộng", 250), ("14.494.000 1.369.360", 334), ("15.900.000 đ", 465)],
    )
    for name in ("subtotal", "vat_total", "total"):
        if name in fields:
            assert fields[name].level is not FieldLevel.SURE


def test_item_table_columns_alone_give_no_totals() -> None:
    fields = _page()
    assert "subtotal" not in fields
    assert "total" not in fields


def test_item_table_heading_with_tax_column_gives_no_total_from_its_first_row() -> None:
    rows: list[Row] = [
        TITLE,
        [("STT Hàng hóa", 56), ("Thành tiền", 320), ("Tiền thuế", 420), ("Tổng tiền", 500)],
        [("1 Hàng hóa mẫu", 56), ("100 000", 320), ("10 000", 420), ("110 000", 500)],
    ]
    fields = fields_of(document_of(rows))
    assert "total" not in fields
    assert "vat_total" not in fields


def test_amounts_that_stand_under_no_heading_are_no_totals() -> None:
    fields = _page(
        [("Tiền hàng Tiền thuế GTGT", 340), ("Thanh toán", 493)],
        [("8 928 000", 56), ("691 250", 110), ("9 619 250", 150)],
    )
    assert "subtotal" not in fields
    assert "vat_total" not in fields
    assert "total" not in fields


def test_two_amounts_under_three_headings_are_check_not_sure() -> None:
    fields = _page(
        [("Tiền hàng Tiền thuế GTGT", 340), ("Thanh toán", 493)],
        [("8 928 000", 335), ("691 250", 413)],
    )
    assert fields["subtotal"].value == Decimal("8928000")
    assert fields["subtotal"].level is FieldLevel.CHECK
    assert fields["vat_total"].level is FieldLevel.CHECK
