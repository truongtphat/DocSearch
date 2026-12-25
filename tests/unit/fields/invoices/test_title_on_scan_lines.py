"""Scan title lines of M15-T30: a logo word before the title, a title with its space lost,
and a sign whose colon OCR dropped (the title's line goes on with the number).

The rules read the OCR text of page 1. Traps: a paper's title, and a sentence that names an invoice,
stay refused.
"""

from __future__ import annotations

import pytest

from docsearch.fields.base import DocumentText
from docsearch.fields.invoices.recognise import is_invoice
from tests.unit.fields.invoices.page_builder import Row, document_of

SIGNS: tuple[Row, ...] = (
    [("Mã số thuế: 0101234567", 56)],
    [("Người mua hàng", 56)],
    [("STT Tên hàng hóa, dịch vụ", 56), ("Thành tiền", 400)],
    [("Cộng tiền hàng: 100.000 đồng", 300)],
)


def _page_doc(title: str) -> DocumentText:
    return document_of([[(title, 56)], *SIGNS])


@pytest.mark.parametrize(
    "title",
    ["LOGO HÓA ĐƠN", "LOCO HÓA ĐƠN", "cco | HÓA ĐƠN", "HOAĐƠN", "HOA DON Số (No.) 00006079"],
)
def test_title_read_from_scan_lines_is_an_invoice(title: str) -> None:
    assert is_invoice(_page_doc(title)) is True


@pytest.mark.parametrize(
    "title",
    ["BIÊN BẢN HÓA ĐƠN", "TỜ TRÌNH HÓA ĐƠN", "Thông báo hóa đơn", "Số hóa đơn: 00000032"],
)
def test_paper_title_or_sentence_is_no_invoice(title: str) -> None:
    assert is_invoice(_page_doc(title)) is False


THREE_SIGNS: tuple[Row, ...] = (
    [("Mã số thuế: 0101234567", 56)],
    [("Người mua hàng", 56)],
    [("Cộng tiền hàng: 100.000 đồng", 300)],
)
BEFORE_WORDS = ("Kèm", "Theo", "Hủy", "Trả", "Số", "Mẫu", "Gửi", "Xuất", "Loại", "Ngày", "Mua")


@pytest.mark.parametrize("word", BEFORE_WORDS)
@pytest.mark.parametrize("case", ["small", "capitals"])
def test_a_word_before_hoa_don_in_a_sentence_is_no_logo_title(word: str, case: str) -> None:
    line = f"{word} hóa đơn" if case == "small" else f"{word.upper()} HÓA ĐƠN"
    assert is_invoice(document_of([[(line, 56)], *THREE_SIGNS])) is False


def test_a_real_title_with_a_logo_word_is_an_invoice_on_the_same_three_signs() -> None:
    assert is_invoice(document_of([[("LOGO HÓA ĐƠN", 56)], *THREE_SIGNS])) is True
