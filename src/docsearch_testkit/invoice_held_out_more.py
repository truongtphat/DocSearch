"""Held-out invoice families, part two (M15-T19): a grid on two pages and a label column.

``grid_two_pages``: the parties in a grid, the items on page one, the per-rate summary and the
totals on page two. ``ledger_column``: labels in a column, each value in a second column, the
date in lower case. Measured only; rule code never reads this module (see ``invoice_held_out``).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, Party, RateSummary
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
)
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, Columns, item_rows, right_text, table_header
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

RIGHT: Final = PAGE_RECT.width - MARGIN
SMALL_PT: Final = 8.5
COLUMNS: Final = Columns(no=56, name=76, unit=300, qty=350, price=410, amount=480)
HEAD: Final = ("STT", "Hàng hóa", "ĐVT", "SL", "Giá", "Tiền")
PARTY_COLUMNS: Final = (56.0, 300.0)
RATE_COLUMNS: Final = (340.0, 460.0, RIGHT)
LABEL_X: Final = 56.0
VALUE_X: Final = 200.0


def _party_row(
    page: PageBuilder, party: Party, role: str, top: float, *, x_name: float, x_tax: float
) -> None:
    """Name and tax code side by side, the address below; the tax code is always a company's."""
    code = party.tax_code or ""
    page.text(x_name, top, party.name, FieldPiece(_name_field(role), party.name, party.name))
    page.text(x_tax, top, code, FieldPiece(_tax_field(role), code, code))
    page.text(x_name, top + ROW_PT, party.address or "", size=SMALL_PT)


def _name_field(role: str) -> str:
    return SELLER_NAME if role == "seller" else BUYER_NAME


def _tax_field(role: str) -> str:
    return SELLER_TAX_CODE if role == "seller" else BUYER_TAX_CODE


def _grid_header(page: PageBuilder, inv: EInvoice) -> None:
    ids = (
        ("Mẫu số", inv.form, INVOICE_FORM, 56.0),
        ("Ký hiệu", inv.serial, INVOICE_SERIAL, 200.0),
        ("Số", inv.number, INVOICE_NUMBER, 340.0),
    )
    for label, value, name, x in ids:
        page.text(x, 104, f"{label} {value}", FieldPiece(name, value, value))


def grid_two_pages(rng: random.Random) -> tuple[PageDraft, ...]:
    """Parties in a grid, the items, then on page two the summary per rate and the totals."""
    inv = draw_invoice(rng, Spec(rows=9, rates=("10%", "8%", "5%")))
    first = PageBuilder()
    first.text(MARGIN, 84, "CHỨNG TỪ BÁN HÀNG", size=12)
    _grid_header(first, inv)
    first.text(PARTY_COLUMNS[0], 130, "Đơn vị", size=SMALL_PT)
    first.text(PARTY_COLUMNS[1], 130, "Mã số thuế", size=SMALL_PT)
    _party_row(first, inv.seller, "seller", 146, x_name=PARTY_COLUMNS[0], x_tax=PARTY_COLUMNS[1])
    _party_row(first, inv.buyer, "buyer", 178, x_name=PARTY_COLUMNS[0], x_tax=PARTY_COLUMNS[1])
    top = table_header(first, 218, COLUMNS, HEAD)
    item_rows(first, top, inv.lines, Style.COMMA, COLUMNS)
    second = PageBuilder()
    second.text(MARGIN, 84, "Tổng hợp theo thuế suất", size=12)
    _summary_grid(second, inv, 110)
    return (first.build(), second.build())


def _summary_grid(page: PageBuilder, inv: EInvoice, top: float) -> None:
    page.text(MARGIN, top, "Thuế suất", size=SMALL_PT)
    right_text(page, RATE_COLUMNS[0], top, "Thành tiền", size=SMALL_PT)
    right_text(page, RATE_COLUMNS[1], top, "Tiền thuế", size=SMALL_PT)
    cursor = top + ROW_PT
    for summary in inv.rate_summaries:
        cursor = _rate_line(page, summary, cursor)
    _total_line(
        page,
        "Cộng",
        drawn(inv.subtotal, "subtotal"),
        drawn(inv.vat_total, "VAT total"),
        base_name=SUBTOTAL,
        vat_name=VAT_TOTAL,
        top=cursor,
    )
    cursor += ROW_PT
    grand = money(inv.total, Style.COMMA)
    page.text(MARGIN, cursor, "Tổng thanh toán")
    right_text(page, RIGHT, cursor, grand, FieldPiece(TOTAL, inv.total, grand))
    words = drawn(inv.total_in_words, "words")
    page.text(MARGIN, cursor + 2 * ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words))
    page.text(
        MARGIN,
        cursor + 4 * ROW_PT,
        f"Đơn vị tiền tệ {inv.currency}",
        FieldPiece(CURRENCY, inv.currency, inv.currency),
    )


def _rate_line(page: PageBuilder, summary: RateSummary, top: float) -> float:
    page.text(MARGIN, top, summary.vat_rate, size=SMALL_PT)
    right_text(
        page, RATE_COLUMNS[0], top, money(summary.taxable_amount, Style.COMMA), size=SMALL_PT
    )
    if summary.vat_amount is not None:
        right_text(
            page, RATE_COLUMNS[1], top, money(summary.vat_amount, Style.COMMA), size=SMALL_PT
        )
    return top + ROW_PT


def _total_line(
    page: PageBuilder,
    label: str,
    base: Decimal,
    vat: Decimal,
    *,
    base_name: str,
    vat_name: str,
    top: float,
) -> None:
    base_text = money(base, Style.COMMA)
    vat_text = money(vat, Style.COMMA)
    page.text(MARGIN, top, label)
    right_text(page, RATE_COLUMNS[0], top, base_text, FieldPiece(base_name, base, base_text))
    right_text(page, RATE_COLUMNS[1], top, vat_text, FieldPiece(vat_name, vat, vat_text))


def ledger_column(rng: random.Random) -> tuple[PageDraft, ...]:
    """Labels in one column, values in the next; the date in lower case, amounts in dong."""
    inv = draw_invoice(rng, Spec(rows=3, rates=("10%",)))
    page = PageBuilder()
    page.text(MARGIN, 90, "BẢNG KÊ HÓA ĐƠN", size=12)
    rows = (
        ("Số hóa đơn", inv.number, INVOICE_NUMBER),
        ("Ký hiệu", inv.serial, INVOICE_SERIAL),
        ("Mẫu số", inv.form, INVOICE_FORM),
        ("Người bán", inv.seller.name, SELLER_NAME),
        ("Mã số thuế bán", inv.seller.tax_code or "", SELLER_TAX_CODE),
        ("Người mua", inv.buyer.name, BUYER_NAME),
        ("Mã số thuế mua", inv.buyer.tax_code or "", BUYER_TAX_CODE),
    )
    cursor = 116.0
    for label, value, name in rows:
        page.text(LABEL_X, cursor, label, size=SMALL_PT)
        page.text(VALUE_X, cursor, value, FieldPiece(name, value, value))
        cursor += ROW_PT
    day = f"ngày {date_short_words(inv.issue_date)}"
    page.text(LABEL_X, cursor, "Ngày lập", size=SMALL_PT)
    page.text(VALUE_X, cursor, day, FieldPiece(ISSUE_DATE, inv.issue_date, day))
    below = item_rows(
        page, table_header(page, cursor + 3 * ROW_PT, COLUMNS, HEAD), inv.lines, Style.DOT, COLUMNS
    )
    _ledger_totals(page, inv, below + ROW_PT)
    return (page.build(),)


def _ledger_totals(page: PageBuilder, inv: EInvoice, top: float) -> None:
    cursor = top
    for label, value, name in (
        ("Cộng tiền hàng", drawn(inv.subtotal, "subtotal"), SUBTOTAL),
        ("Tiền thuế", drawn(inv.vat_total, "VAT total"), VAT_TOTAL),
        ("Tổng tiền", inv.total, TOTAL),
    ):
        text = f"{money(value, Style.DOT)} đ"
        page.text(300.0, cursor, label)
        right_text(page, RIGHT, cursor, text, FieldPiece(name, value, text))
        cursor += ROW_PT
    words = drawn(inv.total_in_words, "words")
    page.text(LABEL_X, cursor + ROW_PT, words, FieldPiece(AMOUNT_IN_WORDS, words, words))
