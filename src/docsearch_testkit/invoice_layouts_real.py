"""Realistic tuning invoices, first part (M15-T32): a ledger head, a framed logo and a letterhead.

``ledger_head``: a two-line title, a full table grid and a payment form. ``logo_title``: a logo
beside the title, the whole page framed, a summary by rate whose last row carries the payment
total, and a lookup line. ``seller_first``: the seller as a letterhead above the title, a buyer
without tax code, a discount row and a summary by rate. Every family shows the required blocks of
``invoice_real_blocks``. Feature checks are in ``tests/unit/testkit``. Values come from
``draw_invoice``. Content is never logged.
"""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_blocks import (
    FRAME_LEFT,
    FRAME_RIGHT,
    amount_in_words,
    frame_box,
    joined_ids,
    lookup_line,
    number_label,
    party_block,
    payment_line,
    signature_block,
    value_piece,
)
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    SUMMARY_LABEL_X,
    TITLE_PT,
    Grid,
    centred,
    date_padded,
    date_piece,
    grid_head,
    item_rows,
    labelled,
    money_piece,
    total_lines,
)
from docsearch_testkit.invoice_real_tables import (
    item_table,
    rate_total_table,
)
from docsearch_testkit.pdf_bytes import MARGIN

SELLER_TAIL: Final = " - Trung tâm Phân phối Miền Trung Thử Nghiệm"
BUYER_TAIL: Final = " & Đối tác (Phân xưởng 2) - Lô Mẫu, Giả Lập"
PHONE_TEXT: Final = "000 000 0000"
ACCOUNT_TEXT: Final = "000-111-222-333"
LEDGER_GRID: Final[Grid] = {
    "no": (float(MARGIN), False),
    "name": (84.0, False),
    "unit": (262.0, False),
    "qty": (330.0, True),
    "price": (400.0, True),
    "amount": (RIGHT, True),
}
LEDGER_HEAD: Final[tuple[dict[str, str], ...]] = (
    {
        "no": "STT",
        "name": "Tên hàng hóa, dịch vụ",
        "unit": "ĐVT",
        "qty": "Số lượng",
        "price": "Đơn giá",
        "amount": "Thành tiền",
    },
    {"name": "(Goods and services)", "qty": "(Quantity)", "price": "(VND)", "amount": "(Amount)"},
)
LEDGER_INDEX: Final[dict[str, str]] = {
    "no": "(1)",
    "name": "(2)",
    "unit": "(3)",
    "qty": "(4)",
    "price": "(5)",
    "amount": "(6)",
}
FRAME_GRID: Final[Grid] = {
    "no": (FRAME_LEFT, False),
    "name": (FRAME_LEFT + 28.0, False),
    "unit": (262.0, False),
    "qty": (330.0, True),
    "price": (390.0, True),
    "rate": (420.0, False),
    "amount": (FRAME_RIGHT, True),
}
LOGO_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa, dịch vụ",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "rate": "Thuế suất",
    "amount": "Thành tiền",
}
SELLER_HEAD_GRID: Final[Grid] = {
    "no": (float(MARGIN), False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (392.0, True),
    "rate": (430.0, False),
    "amount": (RIGHT, True),
}
SELLER_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Tên hàng hóa",
    "qty": "SL",
    "price": "Đơn giá",
    "rate": "Thuế suất",
    "amount": "Thành tiền",
}


def stacked_ids(page: PageBuilder, inv: EInvoice) -> None:
    """Form and serial on one line, the number under them, both ending at the right margin."""
    joined_ids(page, inv, RIGHT, 84.0)
    number_label(page, inv, RIGHT, 98.0)


def ledger_head(rng: random.Random) -> tuple[PageDraft, ...]:
    """The title on two lines, a full grid, labels with a gap and the payment form."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%",)))
    page = PageBuilder()
    centred(page, 84, "HÓA ĐƠN", size=TITLE_PT)
    centred(page, 100, "GIÁ TRỊ GIA TĂNG")
    centred(page, 114, "(VAT INVOICE)", size=SMALL_PT)
    stacked_ids(page, inv)
    centred(page, 130, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    seller_roles = (SELLER_NAME, SELLER_TAX_CODE)
    buyer_roles = (BUYER_NAME, BUYER_TAX_CODE)
    cursor = party_block(page, LEFT, 154.0, "Tên người bán", inv.seller, seller_roles)
    cursor = party_block(page, LEFT, cursor + ROW_PT, "Người mua hàng", inv.buyer, buyer_roles)
    heads = (*LEDGER_HEAD, LEDGER_INDEX)
    cursor = item_table(
        page, cursor + ROW_PT, LEDGER_GRID, heads, inv.lines, Style.SPACE, rules="full"
    )
    rows = (
        ("Cộng tiền hàng", money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.SPACE)),
        (
            "Tiền thuế GTGT (10%)",
            money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.SPACE),
        ),
        ("Tổng cộng tiền thanh toán", money_piece(TOTAL, inv.total, Style.SPACE)),
    )
    cursor = total_lines(page, cursor + ROW_PT, SUMMARY_LABEL_X, rows)
    cursor = amount_in_words(page, inv, cursor + ROW_PT, "Số tiền viết bằng chữ:", capital=True)
    payment_line(page, LEFT, cursor + ROW_PT)
    cursor = signature_block(page, inv, cursor + 3 * ROW_PT, signer="", valid=False)
    return (page.build(),)


def _logo_ids(page: PageBuilder, inv: EInvoice) -> None:
    """Form and series on the right, the number in a box under its label."""
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    right_text(page, FRAME_RIGHT, 70.0, f"Mẫu: {inv.form}", form, size=SMALL_PT)
    right_text(page, FRAME_RIGHT, 84.0, f"Ký hiệu (Series): {inv.serial}", serial, size=SMALL_PT)
    right_text(page, FRAME_RIGHT, 98.0, "Số (No.)", size=SMALL_PT)
    page.box(FRAME_RIGHT - 120.0, 102.0, FRAME_RIGHT, 124.0)
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    right_text(page, FRAME_RIGHT - 6.0, 117.0, inv.number, number)


COLUMN_VALUE_X: Final = 200.0


def _column_party(page: PageBuilder, top: float, inv: EInvoice) -> float:
    """A borderless table: labels in the left column, values in the right one."""
    buyer = inv.buyer
    code = buyer.tax_code or ""
    page.text(FRAME_LEFT, top, "Người mua hàng", size=SMALL_PT)
    page.text(COLUMN_VALUE_X, top, buyer.name, value_piece(BUYER_NAME, buyer.name))
    page.text(FRAME_LEFT, top + ROW_PT, "Mã số thuế", size=SMALL_PT)
    page.text(COLUMN_VALUE_X, top + ROW_PT, code, value_piece(BUYER_TAX_CODE, code))
    page.text(FRAME_LEFT, top + 2 * ROW_PT, "Địa chỉ", size=SMALL_PT)
    page.text(COLUMN_VALUE_X, top + 2 * ROW_PT, buyer.address or "")
    return top + 3 * ROW_PT


def logo_title(rng: random.Random) -> tuple[PageDraft, ...]:
    """A logo box beside the title, a framed page, a summary by rate with the payment total."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%",)))
    page = PageBuilder()
    frame_box(page)
    page.box(FRAME_LEFT, 60.0, FRAME_LEFT + 66.0, 110.0)
    page.text(FRAME_LEFT + 20.0, 88.0, "LOGO", size=SMALL_PT)
    page.text(140.0, 84.0, "HÓA ĐƠN", size=TITLE_PT)
    page.text(140.0, 100.0, "(Bản thể hiện của hóa đơn điện tử)", size=SMALL_PT)
    _logo_ids(page, inv)
    seller = inv.seller
    page.text(FRAME_LEFT, 134.0, seller.name, value_piece(SELLER_NAME, seller.name))
    code = seller.tax_code or ""
    labelled(page, FRAME_LEFT, 150.0, "Mã số thuế", code, value_piece(SELLER_TAX_CODE, code))
    labelled(page, FRAME_LEFT, 164.0, "Địa chỉ", seller.address or "")
    labelled(
        page, FRAME_LEFT, 178.0, "Ngày lập", date_padded(inv.issue_date), date_piece(inv.issue_date)
    )
    cursor = _column_party(page, 200.0, inv)
    cursor = grid_head(page, cursor + ROW_PT, FRAME_GRID, LOGO_HEAD)
    cursor = item_rows(page, cursor, FRAME_GRID, inv.lines, Style.COMMA)
    cursor = rate_total_table(
        page,
        cursor + ROW_PT,
        inv,
        Style.COMMA,
        label_x=270.0,
        cols=(380.0, 430.0, 525.0),
        headings=("Thuế suất", "Tiền trước thuế", "Tiền thuế", "Tổng tiền"),
        marker="đồng",
    )
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Bằng chữ:", capital=True, stop=True, x=FRAME_LEFT
    )
    lookup_line(page, FRAME_LEFT, cursor + ROW_PT)
    cursor = signature_block(
        page, inv, cursor + 3 * ROW_PT, signer="", valid=False, left=FRAME_LEFT, right=300.0
    )
    return (page.build(),)


def _seller_block(page: PageBuilder, inv: EInvoice) -> str:
    """The seller above the title: name in capitals, a dotted tax-code line, the authority line.
    Returns the name as written."""
    seller = replace(inv.seller, name=inv.seller.name.upper())
    page.text(LEFT, 72.0, seller.name, value_piece(SELLER_NAME, seller.name))
    labelled(page, LEFT, 86.0, "Địa chỉ", seller.address or "")
    code = seller.tax_code or ""
    dotted = f"Mã số thuế: ........ {code}"
    page.text(LEFT, 100.0, dotted, value_piece(SELLER_TAX_CODE, code))
    authority = drawn(inv.tax_authority_code, "authority code")
    page.text(LEFT, 114.0, f"Mã của cơ quan thuế: {authority}", size=SMALL_PT)
    return seller.name


def seller_first(rng: random.Random) -> tuple[PageDraft, ...]:
    """The seller as a letterhead, a buyer without tax code, a discount row, a rate table."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%", "8%"), discount=True))
    page = PageBuilder()
    signer = _seller_block(page, inv)
    centred(page, 146.0, "HÓA ĐƠN", size=TITLE_PT)
    joined_ids(page, inv, RIGHT, 132.0)
    number_label(page, inv, RIGHT, 146.0)
    centred(page, 164.0, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    page.text(LEFT, 184.0, "Họ tên người mua hàng", size=SMALL_PT)
    labelled(
        page, LEFT, 198.0, "Tên đơn vị", inv.buyer.name, value_piece(BUYER_NAME, inv.buyer.name)
    )
    labelled(page, LEFT, 212.0, "Địa chỉ", inv.buyer.address or "")
    cursor = grid_head(page, 240.0, SELLER_HEAD_GRID, SELLER_HEAD)
    cursor = item_rows(page, cursor, SELLER_HEAD_GRID, inv.lines, Style.DOT)
    cursor = rate_total_table(
        page,
        cursor + ROW_PT,
        inv,
        Style.DOT,
        label_x=250.0,
        cols=(385.0, 445.0, 525.0),
        headings=("Thuế suất", "Tiền trước thuế", "Tiền thuế", "Tổng tiền"),
        marker="đ",
    )
    cursor = amount_in_words(page, inv, cursor + ROW_PT, "Số tiền viết bằng chữ:", capital=False)
    signature_block(page, inv, cursor + ROW_PT, signer=signer, valid=True)
    return (page.build(),)


REAL_LAYOUTS_FIRST: Final = (ledger_head, logo_title, seller_first)
