"""Recognition of an invoice from page 1's text alone (M15-T13, step 2)."""

from __future__ import annotations

import pytest

from docsearch.fields.invoices.recognise import is_invoice
from tests.unit.fields.invoices.page_builder import SAMPLE_INVOICE, Row, document_of


def _with_first_line(first: str) -> list[Row]:
    rows = [list(row) for row in SAMPLE_INVOICE[0]]
    rows[0] = [(first, 150)]
    return rows


def test_sample_invoice_is_recognised() -> None:
    assert is_invoice(document_of(SAMPLE_INVOICE[0])) is True


def test_english_title_with_signs_is_recognised() -> None:
    rows = _with_first_line("VAT INVOICE")
    assert is_invoice(document_of(rows)) is True


def test_receipt_is_not_an_invoice() -> None:
    rows = _with_first_line("BIÊN LAI THU TIỀN")
    assert is_invoice(document_of(rows)) is False


def test_word_invoice_inside_a_sentence_is_no_title() -> None:
    rows = _with_first_line("Vui lòng gửi hóa đơn trước ngày 05/04/2026")
    assert is_invoice(document_of(rows)) is False


def test_one_sign_is_not_enough() -> None:
    rows = [[("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], [("Mã số thuế: 0101234567", 50)]]
    assert is_invoice(document_of(rows)) is False


def test_one_letter_of_ocr_damage_in_the_title_is_accepted() -> None:
    rows = _with_first_line("HÓA ĐƠN GIÁ TRỊ GIA TANG")
    assert is_invoice(document_of(rows)) is True


def test_title_of_its_own_in_english_is_recognised() -> None:
    rows = [[("INVOICE", 150)], [("Serial No.: 1C26TAA", 50)], [("Mã số thuế: 0101234567", 50)]]
    assert is_invoice(document_of(rows)) is True


def test_title_after_a_company_on_its_line_is_recognised() -> None:
    rows = [
        [("CÔNG TY TNHH MẪU MỘT HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 50)],
        [("Ký hiệu: 1C26TAA", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    assert is_invoice(document_of(rows)) is True


def test_title_sharing_its_line_with_a_sign_is_recognised() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Ký hiệu: 1C26TAA", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    assert is_invoice(document_of(rows)) is True


def test_title_after_a_long_letterhead_is_recognised() -> None:
    letterhead = [[(f"Dòng đầu trang số {index}", 50)] for index in range(8)]
    rows = [
        *letterhead,
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Mã số thuế: 0101234567", 50)],
        [("Thành tiền", 400)],
    ]
    assert is_invoice(document_of(rows)) is True


def test_serial_with_k_is_a_sign_of_an_invoice() -> None:
    rows = [
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ký hiệu: K26TAA", 50)],
        [("Mã số thuế: 0101234567", 50)],
    ]
    assert is_invoice(document_of(rows)) is True


@pytest.mark.parametrize(
    "first_line",
    [
        "BIÊN LAI THU TIỀN",
        "ĐỀ NGHỊ THANH TOÁN HÓA ĐƠN",
        "BÁO GIÁ",
        "PHIẾU GIAO HÀNG",
        "Vui lòng gửi hóa đơn giá trị gia tăng trước ngày 05/04",
        "Hóa đơn số 12 đã thanh toán",
        "Căn cứ hóa đơn giá trị gia tăng số 12",
    ],
)
def test_requests_receipts_quotations_and_mentions_are_not_invoices(first_line: str) -> None:
    rows = [[(first_line, 50)], [("Mã số thuế: 0101234567", 50)], [("Tổng cộng: 110.000", 300)]]
    assert is_invoice(document_of(rows)) is False


def _signs() -> list[list[tuple[str, int]]]:
    return [[("Mã số thuế: 0101234567", 50)], [("Tổng cộng: 1.000", 300)]]


def test_minutes_title_above_the_invoice_title_is_no_invoice() -> None:
    rows = [[("BIÊN BẢN HỦY HÓA ĐƠN", 150)], [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)], *_signs()]
    assert is_invoice(document_of(rows)) is False


def test_invoice_title_after_a_company_name_that_holds_another_paper_is_no_invoice() -> None:
    rows = [[("CÔNG TY TNHH MẪU BẢNG KÊ HÓA ĐƠN", 50)], *_signs()]
    assert is_invoice(document_of(rows)) is False


def test_paper_word_in_an_address_does_not_block_the_invoice_title() -> None:
    rows = [
        [("CÔNG TY TNHH MẪU MỘT", 50)],
        [("Địa chỉ: Số 1 đường Phiếu, Hà Nội", 50)],
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        *_signs(),
    ]
    assert is_invoice(document_of(rows)) is True


def test_sentence_about_another_paper_does_not_block_the_invoice_title() -> None:
    rows = [
        [("Biên bản hủy hóa đơn số 12 đã lập ngày 02/02/2026.", 50)],
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        *_signs(),
    ]
    assert is_invoice(document_of(rows)) is True
