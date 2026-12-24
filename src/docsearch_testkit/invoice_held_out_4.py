"""Held-out invoice layout, part three (M15-T31).

Measured only: rule code never reads this module (guard test ``test_held_out_guard``).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    SELLER_NAME,
    SELLER_TAX_CODE,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn, spaced_code
from docsearch_testkit.invoice_held_out_2 import (
    LABEL_PT,
    RIGHT,
    SMALL_PT,
    TABLE_PT,
    VALUE_PT,
    amount_rows,
    numbers_right,
    words_line,
)
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft, fitting_size
from docsearch_testkit.invoice_parts import ROW_PT, amount_text, right_text
from docsearch_testkit.pdf_bytes import MARGIN

GRID_LABEL_X: Final = MARGIN + 6.0
GRID_VALUE_X: Final = MARGIN + 140.0
GRID_RULES: Final = (182.0, 214.0, 246.0)


def _grid_row(page: PageBuilder, top: float, label: str, value: str, *fields: FieldPiece) -> None:
    """One row of the bordered party table: label and value on one baseline."""
    page.text(GRID_LABEL_X, top, label, size=LABEL_PT)
    size = fitting_size(value, RIGHT - GRID_VALUE_X, VALUE_PT)
    page.text(GRID_VALUE_X, top, value, *fields, size=size)


def _party_grid(page: PageBuilder, inv: EInvoice) -> None:
    """Two parties in a bordered table, one name or tax code per row."""
    page.box(MARGIN, 150.0, RIGHT, 278.0)
    for y in GRID_RULES:
        page.rule(MARGIN, y, RIGHT)
    seller = inv.seller
    buyer = inv.buyer
    seller_tax = drawn(seller.tax_code, "seller tax code")
    buyer_tax = drawn(buyer.tax_code, "buyer tax code")
    seller_spaced = spaced_code(seller_tax)
    _grid_row(
        page,
        168.0,
        "Đơn vị bán:",
        seller.name,
        FieldPiece(SELLER_NAME, seller.name, seller.name),
    )
    _grid_row(
        page,
        200.0,
        "Mã số thuế:",
        seller_spaced,
        FieldPiece(SELLER_TAX_CODE, seller_tax, seller_spaced),
    )
    _grid_row(
        page, 232.0, "Họ tên người mua:", buyer.name, FieldPiece(BUYER_NAME, buyer.name, buyer.name)
    )
    _grid_row(
        page, 264.0, "Mã số thuế:", buyer_tax, FieldPiece(BUYER_TAX_CODE, buyer_tax, buyer_tax)
    )


def _rate_table(page: PageBuilder, inv: EInvoice, top: float) -> float:
    """Item rows with a VAT rate column; the discount row and the notes row come from the lines."""
    page.text(60.0, top, "STT", size=TABLE_PT)
    page.text(86.0, top, "Tên hàng hóa, dịch vụ", size=TABLE_PT)
    right_text(page, 330.0, top, "SL", size=TABLE_PT)
    right_text(page, 410.0, top, "Đơn giá", size=TABLE_PT)
    page.text(420.0, top, "Thuế suất", size=TABLE_PT)
    right_text(page, RIGHT, top, "Thành tiền", size=TABLE_PT)
    cursor = top + ROW_PT
    for index, item in enumerate(inv.lines, start=1):
        page.text(60.0, cursor, str(index), size=TABLE_PT)
        page.text(86.0, cursor, item.name, size=TABLE_PT)
        if item.quantity is not None:
            right_text(page, 330.0, cursor, str(int(item.quantity)), size=TABLE_PT)
        if item.unit_price is not None:
            right_text(page, 410.0, cursor, _money(item.unit_price), size=TABLE_PT)
        page.text(420.0, cursor, item.vat_rate or "", size=TABLE_PT)
        if item.amount is not None:
            right_text(page, RIGHT, cursor, _money(item.amount), size=TABLE_PT)
        cursor += ROW_PT
    return cursor


def _money(value: Decimal) -> str:
    """An amount with dots as thousand separators, no marker."""
    return amount_text(value, Style.DOT)


def draw_03(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 03 (measured only)."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%", "8%"), discount=True))
    page = PageBuilder()
    page.text(MARGIN, 92.0, "HÓA ĐƠN", size=16.0)
    page.text(MARGIN, 110.0, "Hóa đơn giá trị gia tăng", size=SMALL_PT)
    page.box(RIGHT - 170.0, 60.0, RIGHT, 136.0)
    numbers_right(page, inv, 80.0, right=RIGHT - 8.0)
    _party_grid(page, inv)
    cursor = _rate_table(page, inv, 300.0)
    cursor = amount_rows(
        page,
        inv,
        label_x=300.0,
        right=RIGHT,
        style=Style.DOT,
        marker="VNĐ",
        labels=("Cộng tiền hàng", "Tiền thuế GTGT", "Tổng tiền thanh toán"),
        top=cursor + ROW_PT,
    )
    words_line(page, "Số tiền bằng chữ:", drawn(inv.total_in_words, "words"), cursor + ROW_PT)
    page.text(MARGIN, cursor + 3 * ROW_PT, "Ghi chú: hàng đã giao đủ, đúng số lượng.")
    return (page.build(),)
