"""The heading: form, serial, number and issue date (M15-T13, steps 3-5)."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.fields.base import DocumentText
from docsearch.fields.invoices.heading import has_serial, parse_serial
from tests.unit.fields.invoices.page_builder import SAMPLE_INVOICE, document_of, fields_of


def _sample_with(*extra: str, drop: str = "") -> DocumentText:
    rows = [list(row) for row in SAMPLE_INVOICE[0] if not drop or drop not in row[0][0]]
    rows[1:1] = [[(text, 50)] for text in extra]
    return document_of(rows)


def test_new_serial_shape_gives_form_digit_and_year() -> None:
    parsed = parse_serial("1C26TLM")
    assert parsed is not None
    assert (parsed.serial, parsed.form, parsed.year) == ("C26TLM", "1", 2026)


def test_old_serial_shape_gives_year_without_form() -> None:
    parsed = parse_serial("AB/19E")
    assert parsed is not None
    assert (parsed.form, parsed.year) == (None, 2019)


def test_words_have_no_serial_shape() -> None:
    assert parse_serial("Mã số thuế") is None
    assert has_serial("Ký hiệu: C26TLM") is True
    assert has_serial("Mã số thuế") is False


def test_form_is_the_leading_digit_of_a_joined_serial() -> None:
    doc = document_of([[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Ký hiệu: 1C26TLM", 50)]])
    fields = fields_of(doc)
    assert fields["invoice_form"].value == "1"
    assert fields["invoice_serial"].value == "C26TLM"


def test_serial_year_that_differs_from_issue_year_is_check() -> None:
    doc = _sample_with("Ký hiệu hóa đơn: C25TLM", drop="Ký hiệu")
    field = fields_of(doc)["invoice_serial"]
    assert field.value == "C25TLM"
    assert field.level.value == "check"


def test_signing_and_delivery_dates_are_no_issue_date() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ngày ký: 05/04/2026", 300)],
        [("Ngày giao hàng: 02/04/2026", 50)],
    ]
    assert "issue_date" not in fields_of(document_of(rows))


def test_word_form_date_is_read() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ngày (Date) 05 tháng (month) 03 năm (year) 2026", 50)],
    ]
    field = fields_of(document_of(rows))["issue_date"]
    assert field.value == date(2026, 3, 5)


def test_account_number_is_no_invoice_number() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Số tài khoản: 0123456789", 50)]]
    assert "invoice_number" not in fields_of(document_of(rows))


def test_nine_digit_number_is_no_invoice_number() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Số hóa đơn: 123456789", 50)]]
    assert "invoice_number" not in fields_of(document_of(rows))


def test_number_below_the_item_table_is_no_invoice_number() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("STT Tên hàng hóa, dịch vụ", 50), ("Thành tiền", 400)],
        [("Số hóa đơn: 00000032", 50)],
    ]
    assert "invoice_number" not in fields_of(document_of(rows))


def test_blank_form_gives_no_value() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Mẫu số:", 50)]]
    assert "invoice_form" not in fields_of(document_of(rows))


def test_leading_zeros_are_kept_as_written() -> None:
    assert fields_of(document_of(SAMPLE_INVOICE[0]))["invoice_number"].value == "00000032"


@pytest.mark.parametrize(
    "text",
    [
        "Số lượng: 4",
        "Số điện thoại: 0912345678",
        "Số tra cứu: XXXXXXXXXXXX",
        "Số tài khoản: 1234567",
    ],
)
def test_other_numbers_under_the_number_label_are_no_invoice_number(text: str) -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [(text, 50)]]
    assert "invoice_number" not in fields_of(document_of(rows))


def test_date_of_a_contract_named_in_the_heading_is_no_issue_date() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Theo hợp đồng số 05/HĐ ngày 10/01/2026", 50)],
    ]
    assert "issue_date" not in fields_of(document_of(rows))


def test_replaced_invoice_date_does_not_win_over_the_real_date() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Thay thế cho hóa đơn số 00000011 ngày 02/02/2026", 50)],
        [("Ngày 05 tháng 03 năm 2026", 50)],
    ]
    assert fields_of(document_of(rows))["issue_date"].value == date(2026, 3, 5)


def test_date_after_a_place_name_is_the_issue_date() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Hà Nội, ngày 05 tháng 03 năm 2026", 50)]]
    assert fields_of(document_of(rows))["issue_date"].value == date(2026, 3, 5)


def test_date_on_the_serial_line_is_read_from_its_own_cell() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ký hiệu: C26TLM", 50), ("Ngày 05 tháng 03 năm 2026", 400)],
    ]
    fields = fields_of(document_of(rows))
    assert fields["issue_date"].value == date(2026, 3, 5)
    assert fields["invoice_serial"].value == "C26TLM"


def test_signing_phrase_in_a_cell_blocks_its_date_only() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ký ngày 05/04/2026", 300)],
        [("Ngày 01 tháng 04 năm 2026", 50)],
    ]
    assert fields_of(document_of(rows))["issue_date"].value == date(2026, 4, 1)


def test_english_table_heading_ends_the_heading() -> None:
    rows = [
        [("INVOICE", 150)],
        [("Description", 50), ("Unit price", 250), ("Amount", 400)],
        [("Serial No.: 1C26TAA", 50)],
    ]
    assert "invoice_serial" not in fields_of(document_of(rows))


def test_english_name_in_brackets_after_the_vietnamese_label_is_read() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Số (No.): 00000032", 50)]]
    assert fields_of(document_of(rows))["invoice_number"].value == "00000032"


def test_serial_with_four_letters_at_its_end_is_no_serial() -> None:
    assert has_serial("C26TLMX") is False
    assert has_serial("C26TLM") is True


def test_date_beside_a_contract_cell_belongs_to_the_contract() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Hợp đồng số: 05/HĐ", 50), ("Ngày: 10/01/2026", 300)],
    ]
    assert "issue_date" not in fields_of(document_of(rows))


def test_date_beside_an_order_cell_belongs_to_the_order() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Đơn đặt hàng số 7", 50), ("Ngày 10 tháng 01 năm 2026", 300)],
    ]
    assert "issue_date" not in fields_of(document_of(rows))


@pytest.mark.parametrize("left", ["Ký hiệu: 1C26TAA", "Số: 00000032"])
def test_date_beside_a_serial_or_number_cell_is_the_issue_date(left: str) -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [(left, 50), ("Ngày: 10/01/2026", 300)],
    ]
    assert fields_of(document_of(rows))["issue_date"].value == date(2026, 1, 10)


def test_number_beside_a_contract_cell_is_no_invoice_number() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Hợp đồng", 50), ("Số: 0512", 300)],
    ]
    assert "invoice_number" not in fields_of(document_of(rows))


def test_number_beside_a_serial_cell_is_the_invoice_number() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ký hiệu: 1C26TAA", 50), ("Số: 00000032", 300)],
    ]
    assert fields_of(document_of(rows))["invoice_number"].value == "00000032"


def test_serial_and_form_after_the_title_in_one_cell_are_read() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Ký hiệu: 1C26TAA", 50)]]
    fields = fields_of(document_of(rows))
    assert fields["invoice_serial"].value == "C26TAA"
    assert fields["invoice_form"].value == "1"


def test_number_after_the_title_in_one_cell_is_read() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Số: 00000032", 50)]]
    assert fields_of(document_of(rows))["invoice_number"].value == "00000032"


def test_date_directly_after_the_title_in_one_cell_is_read() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Ngày: 05/03/2026", 50)]]
    assert fields_of(document_of(rows))["issue_date"].value == date(2026, 3, 5)


def test_date_after_a_number_in_the_title_cell_is_no_issue_date() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Số: 00000032 Ngày: 05/03/2026", 50)]]
    assert "issue_date" not in fields_of(document_of(rows))


def test_label_after_words_that_are_no_title_does_not_start_its_cell() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ghi chú về hóa đơn Số: 0512", 50)],
    ]
    assert "invoice_number" not in fields_of(document_of(rows))
