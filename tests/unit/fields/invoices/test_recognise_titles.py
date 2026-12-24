"""Recognition of the title forms of invoices, and the papers that are no invoice (M15-T13,
fix round 3, item 2). Each form is tested beside the same paper with another title, so that the
freedom of the rule does not claim the look-alikes."""

from __future__ import annotations

import pytest

from docsearch.fields.invoices.recognise import is_invoice
from tests.unit.fields.invoices.page_builder import SAMPLE_INVOICE, Row, document_of


def _sample_rows() -> list[Row]:
    return [list(row) for row in SAMPLE_INVOICE[0]]


def _with_title(title: str) -> list[Row]:
    rows = _sample_rows()
    rows[0] = [(title, 150)]
    return rows


def _without_title() -> list[Row]:
    return [list(row) for row in SAMPLE_INVOICE[0][1:]]


@pytest.mark.parametrize(
    "title",
    [
        "H Ó A   Đ Ơ N   G I Á   T R Ị   G I A   T Ă N G",
        "VAT HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        "TAX HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        "E-HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        "LIÊN 2 HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        "BẢN THỂ HIỆN CỦA HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
        "INVOICE",
        "VAT INVOICE",
    ],
)
def test_title_forms_are_read(title: str) -> None:
    assert is_invoice(document_of(_with_title(title))) is True


def test_title_after_a_field_above_it_is_read() -> None:
    rows = [[("Phiếu xuất kho số: 12", 50)], *_sample_rows()]
    assert is_invoice(document_of(rows)) is True


def test_title_after_a_legal_note_above_it_is_read() -> None:
    rows = [[("(Theo thông tư 78/2021/TT-BTC)", 50)], *_sample_rows()]
    assert is_invoice(document_of(rows)) is True


def test_title_after_a_sentence_case_note_about_another_paper_is_read() -> None:
    rows = [[("Giấy phép kinh doanh số 12 do sở cấp", 50)], *_sample_rows()]
    assert is_invoice(document_of(rows)) is True


def test_capitals_title_of_another_paper_above_the_invoice_title_is_no_invoice() -> None:
    rows = [[("PHIẾU XUẤT KHO", 50)], *_sample_rows()]
    assert is_invoice(document_of(rows)) is False


def test_proforma_is_no_invoice() -> None:
    assert is_invoice(document_of(_with_title("PROFORMA INVOICE"))) is False


def test_list_title_is_no_invoice() -> None:
    assert is_invoice(document_of(_with_title("BẢNG KÊ HÓA ĐƠN ĐẦU VÀO"))) is False


def test_strict_signs_without_a_title_word_are_an_invoice() -> None:
    assert is_invoice(document_of(_without_title())) is True


def test_strict_signs_with_a_request_title_are_no_invoice() -> None:
    rows = [[("ĐỀ NGHỊ THANH TOÁN", 150)], *_without_title()]
    assert is_invoice(document_of(rows)) is False


def test_strict_signs_with_a_sentence_about_an_invoice_are_no_invoice() -> None:
    rows = [[("Vui lòng gửi hóa đơn trước ngày 05/04/2026", 50)], *_without_title()]
    assert is_invoice(document_of(rows)) is False


def test_strict_signs_need_five_of_six() -> None:
    rows = [[("Mã số thuế: 0101234567", 50)], [("Tổng cộng: 1.000", 300)]]
    assert is_invoice(document_of(rows)) is False
