"""Gate invoice families, part two (M15-T19): boxed parties on page one, a footer with the numbers.

``boxed_pages``: the two parties in boxes with their labels inside, the items on page one and
the totals alone on page two. ``footer_numbers``: the parties stacked with labels above, the
items with their totals as the last rows, the numbers and the words in the footer of the page.
Measured once at the gate; rule code never reads this module (see ``invoice_gate``).
"""

from __future__ import annotations

import random
from typing import Final

from docsearch.domain.invoice import EInvoice, Party
from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    BUYER_NAME,
    BUYER_TAX_CODE,
    CURRENCY,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import (
    Spec,
    Style,
    date_short_words,
    draw_invoice,
    drawn,
    money,
    without_zeros,
)
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, Columns, item_rows, right_text, table_header
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

RIGHT: Final = PAGE_RECT.width - MARGIN
BODY: Final = 9.0
SMALL_PT: Final = 8.5
BOX_TOP: Final = 104.0
BOX_BOTTOM: Final = 196.0
LEFT_BOX: Final = (MARGIN, 290.0)
RIGHT_BOX: Final = (300.0, RIGHT)
COLUMNS: Final = Columns(no=56, name=92, unit=290, qty=340, price=390, amount=470)
HEAD: Final = ("Số TT", "Tên hàng", "Đơn vị", "Lượng", "Giá", "Tiền")
FOOTER_Y: Final = 760.0


def _party_box(page: PageBuilder, party: Party, label: str, span: tuple[float, float]) -> None:
    """A box with the role label inside; name, tax code and address under it."""
    left, right = span
    page.box(left, BOX_TOP, right, BOX_BOTTOM)
    page.text(left + 8, BOX_TOP + 16, label, size=SMALL_PT)
    seller = label == "Người bán"
    name = SELLER_NAME if seller else BUYER_NAME
    tax_name = SELLER_TAX_CODE if seller else BUYER_TAX_CODE
    code = party.tax_code or ""
    page.text(
        left + 8, BOX_TOP + 34, party.name, FieldPiece(name, party.name, party.name), size=BODY
    )
    page.text(left + 8, BOX_TOP + 50, f"Mã số {code}", FieldPiece(tax_name, code, code), size=BODY)
    page.text(left + 8, BOX_TOP + 66, party.address or "", size=SMALL_PT)


def boxed_pages(rng: random.Random) -> tuple[PageDraft, ...]:
    """Two parties in boxes, the items on page one; the totals alone on page two."""
    inv = draw_invoice(rng, Spec(rows=10, rates=("10%", "8%")))
    first = PageBuilder()
    first.text(MARGIN, 90, "HÓA ĐƠN", size=12)
    _party_box(first, inv.seller, "Người bán", LEFT_BOX)
    _party_box(first, inv.buyer, "Người mua", RIGHT_BOX)
    head = table_header(first, 232, COLUMNS, HEAD)
    item_rows(first, head, inv.lines, Style.COMMA, COLUMNS)
    _footer_numbers(first, inv)
    second = PageBuilder()
    _totals_page(second, inv)
    return (first.build(), second.build())


def _footer_numbers(page: PageBuilder, inv: EInvoice) -> None:
    number = without_zeros(inv.number)
    page.text(MARGIN, FOOTER_Y, f"Mẫu {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    page.text(
        190, FOOTER_Y, f"Ký hiệu {inv.serial}", FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    )
    page.text(340, FOOTER_Y, f"Số {number}", FieldPiece(INVOICE_NUMBER, number, number))


def _totals_page(page: PageBuilder, inv: EInvoice) -> None:
    page.text(MARGIN, 90, "Tổng kết", size=12)
    cursor = 120.0
    for label, name, value in (
        ("Cộng tiền hàng", SUBTOTAL, drawn(inv.subtotal, "subtotal")),
        ("Thuế giá trị gia tăng", VAT_TOTAL, drawn(inv.vat_total, "VAT total")),
        ("Tổng số tiền thanh toán", TOTAL, inv.total),
    ):
        text = money(value, Style.COMMA)
        page.text(MARGIN, cursor, label)
        right_text(page, RIGHT, cursor, text, FieldPiece(name, value, text))
        cursor += ROW_PT
    words = drawn(inv.total_in_words, "words")
    page.text(MARGIN, cursor + 2 * ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words))
    page.text(
        MARGIN,
        cursor + 4 * ROW_PT,
        f"Đơn vị tiền tệ {inv.currency}",
        FieldPiece(CURRENCY, inv.currency, inv.currency),
    )


def footer_numbers(rng: random.Random) -> tuple[PageDraft, ...]:
    """Parties stacked, totals as the last rows of the table, numbers and words in the footer."""
    inv = draw_invoice(rng, Spec(rows=11, rates=("10%",)))
    page = PageBuilder()
    page.text(MARGIN, 88, "HÓA ĐƠN BÁN HÀNG", size=12)
    cursor = _stacked_party(
        page, "Người bán hàng", inv.seller, SELLER_NAME, SELLER_TAX_CODE, top=110
    )
    cursor = _stacked_party(
        page, "Người mua hàng", inv.buyer, BUYER_NAME, BUYER_TAX_CODE, top=cursor + 16
    )
    day = date_short_words(inv.issue_date)
    page.text(
        MARGIN, cursor + 16, f"ngày {day}", FieldPiece(ISSUE_DATE, inv.issue_date, f"ngày {day}")
    )
    below = item_rows(
        page, table_header(page, cursor + 40, COLUMNS, HEAD), inv.lines, Style.DOT, COLUMNS
    )
    _table_totals(page, inv, below)
    _footer_numbers(page, inv)
    _footer(page, inv)
    return (page.build(),)


def _stacked_party(
    page: PageBuilder, label: str, party: Party, name: str, tax_name: str, *, top: float
) -> float:
    page.text(MARGIN, top, label, size=SMALL_PT)
    page.text(MARGIN, top + 13, party.name, FieldPiece(name, party.name, party.name), size=BODY)
    code = party.tax_code or ""
    page.text(MARGIN, top + 26, f"mã số thuế {code}", FieldPiece(tax_name, code, code), size=BODY)
    page.text(MARGIN, top + 39, party.address or "", size=SMALL_PT)
    return top + 39


def _table_totals(page: PageBuilder, inv: EInvoice, top: float) -> None:
    cursor = top
    for label, name, value in (
        ("Cộng", SUBTOTAL, drawn(inv.subtotal, "subtotal")),
        ("Thuế", VAT_TOTAL, drawn(inv.vat_total, "VAT total")),
        ("Tổng", TOTAL, inv.total),
    ):
        text = f"{money(value, Style.DOT)}đ"
        page.text(COLUMNS.name, cursor, label, size=BODY)
        right_text(page, RIGHT, cursor, text, FieldPiece(name, value, text), size=BODY)
        cursor += ROW_PT


def _footer(page: PageBuilder, inv: EInvoice) -> None:
    words = drawn(inv.total_in_words, "words")
    spelled = FieldPiece(AMOUNT_IN_WORDS, words, words)
    page.text(MARGIN, FOOTER_Y - 40, f"Viết bằng chữ: {words}", spelled, size=SMALL_PT)
    currency = FieldPiece(CURRENCY, inv.currency, inv.currency)
    page.text(MARGIN, FOOTER_Y + 14, f"Đơn vị tiền tệ {inv.currency}", currency, size=SMALL_PT)
