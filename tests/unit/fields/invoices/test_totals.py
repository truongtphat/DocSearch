"""Subtotal, VAT, total, currency and amount in words (M15-T13, steps 3-4, fix round 1)."""

from __future__ import annotations

from decimal import Decimal

from docsearch.domain.document_fields import RecordSource
from tests.unit.fields.invoices.page_builder import (
    SAMPLE_INVOICE,
    Row,
    document_of,
    fields_of,
    replaced_row,
)

HEADING: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]


def _totals_rows(
    subtotal: str = "Cộng tiền hàng: 100.000 đồng",
    vat: str = "Tiền thuế GTGT: 10.000 đồng",
    total: str = "Tổng cộng thanh toán: 110.000 đồng",
    words: str = "Số tiền viết bằng chữ: Một trăm mười nghìn đồng chẵn",
) -> list[Row]:
    """The sample page with its four total lines replaced."""
    rows = [list(row) for row in SAMPLE_INVOICE[0]]
    rows = replaced_row(rows, "Cộng tiền hàng", [[(subtotal, 300)]])
    rows = replaced_row(rows, "Tiền thuế GTGT", [[(vat, 300)]])
    rows = replaced_row(rows, "Tổng cộng thanh toán", [[(total, 300)]])
    return replaced_row(rows, "Số tiền viết bằng chữ", [[(words, 50)]])


def _without_totals() -> list[Row]:
    """The sample page with no total lines (only the item table and the heading)."""
    rows = _totals_rows()
    for label in ("Cộng tiền hàng", "Tiền thuế GTGT", "Tổng cộng thanh toán", "Số tiền viết"):
        rows = replaced_row(rows, label, [])
    return rows


def test_subtotal_vat_and_total_agree_with_each_other() -> None:
    fields = fields_of(document_of(SAMPLE_INVOICE[0]))
    assert fields["subtotal"].value == Decimal("100000")
    assert fields["vat_total"].value == Decimal("10000")
    assert fields["total"].value == Decimal("110000")
    assert all(fields[name].level.value == "sure" for name in ("subtotal", "vat_total", "total"))


def test_sum_that_does_not_add_up_is_check_on_all_three() -> None:
    fields = fields_of(document_of(_totals_rows(total="Tổng cộng thanh toán: 120.000 đồng")))
    for name in ("subtotal", "vat_total", "total"):
        assert fields[name].level.value == "check", name
        assert "check_failed" in fields[name].reasons, name


def test_total_that_differs_from_the_words_is_check() -> None:
    words = "Số tiền viết bằng chữ: Một trăm hai mươi nghìn đồng chẵn"
    fields = fields_of(document_of(_totals_rows(words=words)))
    assert fields["total"].level.value == "check"
    assert "check_failed" in fields["total"].reasons


def test_currency_line_gives_the_currency_code() -> None:
    rows = [*_totals_rows(), [("Loại tiền: USD", 300)]]
    assert fields_of(document_of(rows))["currency"].value == "USD"


def test_no_printed_currency_gives_no_currency() -> None:
    rows = _totals_rows(
        subtotal="Cộng tiền hàng: 100.000",
        vat="Tiền thuế GTGT: 10.000",
        total="Tổng cộng thanh toán: 110.000",
        words="Số tiền viết bằng chữ: Một trăm mười nghìn",
    )
    assert "currency" not in fields_of(document_of(rows))


def test_ocr_dong_mark_read_as_d_is_check_with_a_doubt() -> None:
    fields = fields_of(document_of(_totals_rows(subtotal="Cộng tiền hàng: 100.000 d")))
    assert fields["subtotal"].value == Decimal("100000")
    assert fields["subtotal"].level.value == "check"
    assert "marker_repaired" in fields["subtotal"].reasons


def test_amount_in_words_has_no_closing_full_stop() -> None:
    words = "Số tiền viết bằng chữ: Một trăm mười nghìn đồng chẵn."
    value = fields_of(document_of(_totals_rows(words=words)))["amount_in_words"].value
    assert value == "Một trăm mười nghìn đồng chẵn"


def test_amount_in_words_wrapped_to_a_second_line_is_joined() -> None:
    rows = _totals_rows(words="Số tiền viết bằng chữ: Một trăm mười")
    rows.append([("nghìn đồng chẵn", 50)])
    value = fields_of(document_of(rows))["amount_in_words"].value
    assert value == "Một trăm mười nghìn đồng chẵn"


def test_amount_in_words_wrapped_over_three_lines_is_joined() -> None:
    rows = _totals_rows(words="Số tiền viết bằng chữ: Một trăm")
    rows.append([("mười nghìn", 50)])
    rows.append([("đồng chẵn.", 50)])
    value = fields_of(document_of(rows))["amount_in_words"].value
    assert value == "Một trăm mười nghìn đồng chẵn"


def test_scanned_wording_is_never_sure() -> None:
    doc = document_of(SAMPLE_INVOICE[0], source=RecordSource.SCAN, confidence=99.0)
    field = fields_of(doc)["amount_in_words"]
    assert field.level.value != "sure"
    assert "scan_wording" in field.reasons


def test_discount_line_is_no_subtotal() -> None:
    rows = _totals_rows()
    rows = replaced_row(rows, "Cộng tiền hàng", [[("Chiết khấu thương mại: 5.000 đồng", 300)]])
    assert "subtotal" not in fields_of(document_of(rows))


def test_table_total_row_that_adds_up_gives_subtotal_vat_and_total() -> None:
    row: Row = [("Tổng cộng", 50), ("100.000", 200), ("10.000", 320), ("110.000", 450)]
    fields = fields_of(document_of([HEADING, row]))
    assert fields["subtotal"].value == Decimal("100000")
    assert fields["vat_total"].value == Decimal("10000")
    assert fields["total"].value == Decimal("110000")


def test_table_total_row_that_does_not_add_up_gives_no_value() -> None:
    row: Row = [("Tổng cộng", 50), ("100.000", 200), ("10.000", 320), ("115.000", 450)]
    fields = fields_of(document_of([HEADING, row]))
    assert not {"subtotal", "vat_total", "total"} & set(fields)


def test_table_row_with_two_amounts_gives_no_total() -> None:
    row: Row = [("Tổng cộng", 50), ("100.000", 320), ("110.000", 450)]
    assert "total" not in fields_of(document_of([HEADING, row]))


def test_two_rate_lines_without_a_vat_total_give_no_vat() -> None:
    rows = _without_totals()
    rows += [
        [("Cộng tiền hàng: 300.000", 300)],
        [("Thuế GTGT 8%: 8.000 đồng", 300)],
        [("Thuế GTGT 10%: 20.000 đồng", 300)],
        [("Tổng cộng thanh toán: 328.000 đồng", 300)],
    ]
    fields = fields_of(document_of(rows))
    assert "vat_total" not in fields
    assert fields["subtotal"].value == Decimal("300000")


def test_one_rate_line_that_adds_up_is_the_vat_total() -> None:
    rows = _without_totals()
    rows += [
        [("Cộng tiền hàng: 100.000", 300)],
        [("Thuế suất GTGT: 10%", 50), ("Tiền thuế GTGT: 10.000", 300)],
        [("Tổng cộng thanh toán: 110.000", 300)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["vat_total"].value == Decimal("10000")
    assert fields["vat_total"].level.value == "sure"


def test_one_rate_line_that_does_not_add_up_gives_no_vat() -> None:
    rows = _without_totals()
    rows += [
        [("Cộng tiền hàng: 100.000", 300)],
        [("Thuế GTGT (10%): 10.000", 300)],
        [("Tổng cộng thanh toán: 120.000", 300)],
    ]
    assert "vat_total" not in fields_of(document_of(rows))


def test_sales_total_line_alone_is_the_total() -> None:
    rows = [
        [("HÓA ĐƠN BÁN HÀNG", 150)],
        [("Cộng tiền bán hàng hóa, dịch vụ: 100.000 đồng", 300)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["total"].value == Decimal("100000")
    assert fields["total"].level.value == "sure"
    assert "subtotal" not in fields
    assert "vat_total" not in fields


def test_sales_total_line_without_the_comma_is_the_total() -> None:
    rows = [[("Cộng tiền bán hàng hóa dịch vụ: 100.000", 300)]]
    assert fields_of(document_of(rows))["total"].value == Decimal("100000")


def test_sales_total_line_with_another_total_label_is_the_subtotal() -> None:
    rows = [
        *_without_totals(),
        [("Cộng tiền bán hàng hóa, dịch vụ: 100.000", 300)],
        [("Tổng cộng thanh toán: 100.000", 300)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["subtotal"].value == Decimal("100000")
    assert fields["total"].value == Decimal("100000")
    assert "vat_total" not in fields


def test_sales_line_with_no_amount_gives_no_total() -> None:
    rows = [[("Cộng tiền bán hàng hóa, dịch vụ:", 300)]]
    assert "total" not in fields_of(document_of(rows))
