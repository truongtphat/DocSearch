"""Held-out invoice layouts, part two (M15-T31): three layouts and two look-alikes.

Measured only: rule code never reads this module (guard test ``test_held_out_guard``).
"""

from __future__ import annotations

import random
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    CURRENCY,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
)
from docsearch_testkit.invoice_content import (
    Spec,
    Style,
    date_dashes,
    date_slash,
    draw_invoice,
    drawn,
    spaced_code,
    without_zeros,
)
from docsearch_testkit.invoice_held_out_2 import (
    ITEM_COLUMNS,
    ITEM_HEAD,
    amount_rows,
    centred,
    labelled,
    numbers_right,
    words_line,
)
from docsearch_testkit.invoice_page import (
    BODY_PT,
    FieldPiece,
    PageBuilder,
    PageDraft,
)
from docsearch_testkit.invoice_parts import (
    ROW_PT,
    Columns,
    amount_text,
    item_rows,
    stacked,
    table_header,
)
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

SMALL_PT: Final = 8.5
LOWER_HEAD: Final = (
    ("STT", ""),
    ("Tên hàng", "hóa, dịch vụ"),
    ("Số", "lượng"),
    ("Đơn", "giá"),
    ("Thành", "tiền"),
)
LOWER_COLUMNS: Final = Columns(no=56, name=84, unit=None, qty=310, price=380, amount=460)
BILINGUAL_HEAD: Final = ("No.", "Description", "Qty", "Unit price", "Amount")
BILINGUAL_COLUMNS: Final = Columns(no=56, name=90, unit=None, qty=320, price=390, amount=470)
RIGHT: Final = float(PAGE_RECT.width - MARGIN)
SLIP_HEAD: Final = ("STT", "Tên hàng hóa", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền")


def _parties_stacked(
    page: PageBuilder, inv: EInvoice, top: float, labels: tuple[str, str]
) -> float:
    """Each party as a name under its label, then the tax code and the address; returns the
    next free baseline."""
    seller_label, buyer_label = labels
    cursor = stacked(
        page, MARGIN, top, seller_label, FieldPiece(SELLER_NAME, inv.seller.name, inv.seller.name)
    )
    tax = drawn(inv.seller.tax_code, "seller tax code")
    labelled(
        page,
        cursor,
        "Mã số thuế:",
        spaced_code(tax),
        FieldPiece(SELLER_TAX_CODE, tax, spaced_code(tax)),
    )
    cursor += ROW_PT
    cursor = stacked(
        page,
        MARGIN,
        cursor + ROW_PT,
        buyer_label,
        FieldPiece(BUYER_NAME, inv.buyer.name, inv.buyer.name),
    )
    buyer_tax = drawn(inv.buyer.tax_code, "buyer tax code")
    labelled(
        page, cursor, "Mã số thuế:", buyer_tax, FieldPiece(BUYER_TAX_CODE, buyer_tax, buyer_tax)
    )
    cursor += ROW_PT
    labelled(page, cursor, "Địa chỉ:", inv.buyer.address or "")
    return cursor + ROW_PT


def draw_04(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 04 (measured only), two pages."""
    inv = draw_invoice(rng, Spec(rows=10, rates=("10%",)))
    first = PageBuilder()
    first.text(MARGIN, 96.0, "Hóa đơn bán hàng", size=14.0)
    numbers_right(first, inv, 96.0)
    cursor = _parties_stacked(first, inv, 170.0, ("người bán:", "người mua:"))
    head = table_header(first, cursor + ROW_PT, ITEM_COLUMNS, ITEM_HEAD)
    item_rows(first, head, inv.lines[:6], Style.DOT, ITEM_COLUMNS)
    second = PageBuilder()
    second.text(MARGIN, 84.0, "Trang 2 (tiếp theo)", size=SMALL_PT)
    head = table_header(second, 110.0, ITEM_COLUMNS, ITEM_HEAD)
    below = item_rows(second, head, inv.lines[6:], Style.DOT, ITEM_COLUMNS)
    cursor = amount_rows(
        second,
        inv,
        label_x=300.0,
        right=RIGHT,
        style=Style.DOT,
        marker="đồng",
        labels=("cộng tiền hàng", "thuế gtgt", "tổng cộng thanh toán"),
        top=below + ROW_PT,
    )
    words = drawn(inv.total_in_words, "words").lower()
    words_line(second, "số tiền bằng chữ:", words, cursor + ROW_PT)
    return (first.build(), second.build())


def _two_line_head(
    page: PageBuilder, top: float, cols: Columns, heads: tuple[tuple[str, str], ...]
) -> float:
    """Column headings on two lines; the second line is empty for a one-word heading."""
    spots = (cols.no, cols.name, cols.qty, cols.price, cols.amount)
    for x, (upper, lower) in zip(spots, heads, strict=True):
        page.text(x, top, upper, size=SMALL_PT)
        if lower:
            page.text(x, top + 12.0, lower, size=SMALL_PT)
    return top + 12.0 + ROW_PT


def draw_05(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 05 (measured only)."""
    inv = draw_invoice(rng, Spec(rows=7, rates=("10%",)))
    page = PageBuilder()
    page.text(MARGIN, 90.0, "Hóa đơn bán hàng", size=13.0)
    day = date_dashes(inv.issue_date)
    page.text(MARGIN, 108.0, f"ngày {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    number = without_zeros(inv.number)
    page.text(MARGIN, 126.0, f"số {number}", FieldPiece(INVOICE_NUMBER, number, number))
    page.text(
        200.0, 126.0, f"ký hiệu {inv.serial}", FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    )
    page.text(330.0, 126.0, f"mẫu số {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    cursor = _parties_stacked(page, inv, 160.0, ("bên bán:", "bên mua:"))
    head = _two_line_head(page, cursor + ROW_PT, LOWER_COLUMNS, LOWER_HEAD)
    below = item_rows(page, head, inv.lines, Style.SPACE, LOWER_COLUMNS)
    cursor = amount_rows(
        page,
        inv,
        label_x=330.0,
        right=RIGHT,
        style=Style.SPACE,
        marker="",
        labels=("tiền hàng", "thuế gtgt", "tổng tiền"),
        top=below + ROW_PT,
    )
    currency = inv.currency
    page.text(
        MARGIN,
        cursor + ROW_PT,
        f"đơn vị tiền tệ: {currency}",
        FieldPiece(CURRENCY, currency, currency),
    )
    words = drawn(inv.total_in_words, "words").lower()
    words_line(page, "bằng chữ:", words, cursor + 2 * ROW_PT, tail=".")
    return (page.build(),)


def draw_06(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 06 (measured only)."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%",)))
    page = PageBuilder()
    centred(page, 88.0, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 13.0)
    centred(page, 104.0, "VAT INVOICE", SMALL_PT)
    number = without_zeros(inv.number)
    line = f"Mẫu số: {inv.form}   Ký hiệu: {inv.serial}   Số: {number}"
    centred(
        page,
        124.0,
        line,
        BODY_PT,
        FieldPiece(INVOICE_FORM, inv.form, inv.form),
        FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial),
        FieldPiece(INVOICE_NUMBER, number, number),
    )
    cursor = _parties_stacked(page, inv, 152.0, ("Seller (Đơn vị bán hàng):", "Buyer (Người mua):"))
    head = table_header(page, cursor + ROW_PT, BILINGUAL_COLUMNS, BILINGUAL_HEAD)
    below = item_rows(page, head, inv.lines, Style.COMMA, BILINGUAL_COLUMNS)
    cursor = amount_rows(
        page,
        inv,
        label_x=300.0,
        right=RIGHT,
        style=Style.COMMA,
        marker="",
        labels=("Subtotal (Cộng tiền hàng)", "VAT (Thuế GTGT)", "Total (Tổng cộng)"),
        top=below + ROW_PT,
    )
    words_line(page, "In words (Bằng chữ):", drawn(inv.total_in_words, "words"), cursor + ROW_PT)
    currency = inv.currency
    page.text(
        300.0,
        cursor + 3 * ROW_PT,
        f"Currency (Đơn vị tiền tệ): {currency}",
        FieldPiece(CURRENCY, currency, currency),
        size=SMALL_PT,
    )
    return (page.build(),)


def draw_07(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out look-alike 07 (measured only, no fields)."""
    inv = draw_invoice(rng, Spec(rows=4))
    page = PageBuilder()
    centred(page, 92.0, "PHIẾU XUẤT KHO", 13.0)
    page.text(MARGIN, 124.0, f"Ngày {date_slash(inv.issue_date)}")
    labelled(page, 142.0, "Xuất cho:", inv.buyer.name)
    labelled(page, 158.0, "Địa chỉ:", inv.buyer.address or "")
    labelled(page, 174.0, "Lý do xuất kho:", "bán hàng theo đơn đặt")
    head = table_header(page, 206.0, ITEM_COLUMNS, SLIP_HEAD)
    below = item_rows(page, head, inv.lines, Style.DOT, ITEM_COLUMNS)
    page.text(MARGIN, below + 3 * ROW_PT, "Người lập phiếu")
    page.text(300.0, below + 3 * ROW_PT, "Thủ kho")
    return (page.build(),)


def draw_08(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out look-alike 08 (measured only, no fields)."""
    inv = draw_invoice(rng, Spec(rows=3))
    page = PageBuilder()
    page.text(MARGIN, 96.0, "GIẤY XÁC NHẬN CÔNG NỢ", size=13.0)
    page.text(MARGIN, 124.0, f"Kính gửi: {inv.buyer.name}")
    page.text(
        MARGIN,
        146.0,
        f"Chúng tôi xác nhận số dư công nợ tính đến ngày {date_slash(inv.issue_date)}.",
    )
    cursor = 170.0
    for index, amount in enumerate((inv.total, inv.total - 1000, inv.total + 2000), start=1):
        value = amount_text(amount, Style.DOT, "đồng")
        page.text(MARGIN + 12.0, cursor, f"{index}. Khoản thanh toán còn lại: {value}")
        cursor += ROW_PT
    page.text(MARGIN, cursor + ROW_PT, "Đề nghị quý đơn vị xác nhận và phản hồi trong bảy ngày.")
    page.text(300.0, cursor + 4 * ROW_PT, "Kế toán trưởng")
    return (page.build(),)
