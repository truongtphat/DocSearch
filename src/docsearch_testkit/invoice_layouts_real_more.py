"""Realistic tuning invoices, second part (M15-T32): wide names, English labels, a framed name.

``wide_names``: company names of 60 to 90 characters on one line, labels right-aligned against a
column with each amount to the right of its label, the buyer's name under its label, horizontal
table lines and the amount in words under its label. ``english_labels``: a bilingual date, labels
with their English form, a full grid and the three numbers of the totals under their headings.
``two_line_names``: a framed page, a buyer's name too long for its column (it wraps; its passage is
the first line),
and the amount in words under its label. Feature checks are in ``tests/unit/testkit``. Values
come from ``draw_invoice``. Content is never logged.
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
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import Spec, Style, draw_invoice, drawn
from docsearch_testkit.invoice_layouts_real import BUYER_TAIL, PHONE_TEXT, SELLER_TAIL
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder, PageDraft
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_blocks import (
    FRAME_LEFT,
    FRAME_RIGHT,
    NAME_WIDTH,
    amount_in_words,
    fit_name,
    frame_box,
    joined_ids,
    lookup_line,
    number_label,
    payment_line,
    signature_block,
    value_piece,
)
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    TITLE_PT,
    VALUE_GAP,
    Grid,
    bilingual_date,
    centred,
    date_padded,
    date_piece,
    english_code,
    labelled,
    money_piece,
    three_numbers,
    total_money,
)
from docsearch_testkit.invoice_real_tables import (
    item_table,
    right_label_rows,
    total_rows,
)

WIDE_GRID: Final[Grid] = {
    "no": (float(LEFT), False),
    "name": (84.0, False),
    "unit": (300.0, False),
    "qty": (352.0, True),
    "price": (415.0, True),
    "amount": (RIGHT, True),
}
WIDE_HEAD: Final[dict[str, str]] = {
    "no": "STT",
    "name": "Hàng hóa, dịch vụ",
    "unit": "ĐVT",
    "qty": "SL",
    "price": "Đơn giá",
    "amount": "Thành tiền",
}
WIDE_SECONDS: Final[dict[int, str]] = {1: "phiên bản thử nghiệm", 3: "gói cài đặt mẫu"}
WIDE_LABEL_END: Final = 430.0
ENGLISH_GRID: Final[Grid] = {
    "no": (LEFT, False),
    "name": (84.0, False),
    "qty": (330.0, True),
    "price": (400.0, True),
    "amount": (RIGHT, True),
}
ENGLISH_HEAD: Final[tuple[dict[str, str], ...]] = (
    {"no": "STT", "name": "Tên hàng hóa", "qty": "SL", "price": "Đơn giá", "amount": "Thành tiền"},
    {
        "no": "(No.)",
        "name": "(Description)",
        "qty": "(Qty)",
        "price": "(Unit price)",
        "amount": "(Amount)",
    },
    {"no": "(1)", "name": "(2)", "qty": "(3)", "price": "(4)", "amount": "(5)"},
)
FRAME_GRID: Final[Grid] = {
    "no": (FRAME_LEFT, False),
    "name": (FRAME_LEFT + 28.0, False),
    "qty": (340.0, True),
    "price": (400.0, True),
    "amount": (FRAME_RIGHT, True),
}
FRAME_HEAD: Final[tuple[dict[str, str], ...]] = (
    {
        "no": "STT",
        "name": "Tên hàng hóa, dịch vụ",
        "qty": "SL",
        "price": "Đơn giá",
        "amount": "Thành tiền",
    },
    {"price": "(VND)"},
)
VALUE_X: Final[float] = FRAME_LEFT + VALUE_GAP
WRAPPED_TOP: Final = 190.0


def _wide_party_lines(page: PageBuilder, seller_code: str, seller_address: str) -> None:
    """The tax code, the address, the phone and the bank account under the seller's name."""
    labelled(
        page, LEFT, 138.0, "Mã số thuế", seller_code, value_piece(SELLER_TAX_CODE, seller_code)
    )
    page.text(LEFT, 152.0, f"Địa chỉ: {seller_address}", size=SMALL_PT)
    page.text(LEFT, 166.0, f"Điện thoại: {PHONE_TEXT}", size=SMALL_PT)
    page.text(LEFT, 180.0, "Số tài khoản: 000-111-222-333 tại Ngân hàng Thử Nghiệm", size=SMALL_PT)


def wide_names(rng: random.Random) -> tuple[PageDraft, ...]:
    """Names of 60 to 90 characters on one line, labels right-aligned, horizontal table lines."""
    inv = draw_invoice(rng, Spec(rows=4, rates=("10%",)))
    seller = replace(inv.seller, name=f"{inv.seller.name}{SELLER_TAIL}")
    buyer = replace(inv.buyer, name=f"{inv.buyer.name}{BUYER_TAIL}")
    page = PageBuilder()
    centred(page, 84, "HÓA ĐƠN", size=TITLE_PT)
    joined_ids(page, inv, RIGHT, 84.0)
    number_label(page, inv, RIGHT, 98.0)
    centred(page, 110, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    page.text(LEFT, 124.0, seller.name, value_piece(SELLER_NAME, seller.name))
    _wide_party_lines(page, seller.tax_code or "", seller.address or "")
    page.text(LEFT, 200.0, "Người mua hàng", size=SMALL_PT)
    page.text(LEFT, 214.0, buyer.name, value_piece(BUYER_NAME, buyer.name))
    labelled(
        page,
        LEFT,
        228.0,
        "Mã số thuế",
        buyer.tax_code or "",
        value_piece(BUYER_TAX_CODE, buyer.tax_code or ""),
    )
    labelled(page, LEFT, 242.0, "Địa chỉ", buyer.address or "")
    cursor = item_table(
        page,
        262.0,
        WIDE_GRID,
        (WIDE_HEAD,),
        inv.lines,
        Style.COMMA,
        rules="horizontal",
        seconds=WIDE_SECONDS,
    )
    note = f"Ghi chú: Hàng đã giao đủ, đối chiếu ngày {date_padded(inv.issue_date)}."
    page.text(LEFT, cursor + ROW_PT, note, size=SMALL_PT)
    lookup_line(page, LEFT, cursor + 2 * ROW_PT)
    rows = (
        (
            "Cộng tiền hàng",
            money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.COMMA, "VND"),
        ),
        (
            "Thuế GTGT (10%)",
            money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.COMMA, "VND"),
        ),
        ("Tổng cộng tiền thanh toán", total_money(inv.total, Style.COMMA, "VND")),
    )
    cursor = right_label_rows(page, cursor + 4 * ROW_PT, WIDE_LABEL_END, rows)
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Tổng tiền bằng chữ:", capital=True, below=True
    )
    signature_block(page, inv, cursor + ROW_PT, signer="", valid=False)
    return (page.build(),)


def _english_parties(page: PageBuilder, inv: EInvoice) -> None:
    """The seller and the buyer with their English labels, each address under its tax code."""
    seller, buyer = inv.seller, inv.buyer
    page.text(LEFT, 136.0, "Đơn vị bán hàng", size=SMALL_PT)
    page.text(LEFT, 150.0, seller.name, value_piece(SELLER_NAME, seller.name))
    seller_code = seller.tax_code or ""
    english_code(page, 168.0, seller_code, value_piece(SELLER_TAX_CODE, seller_code))
    labelled(page, LEFT, 198.0, "Địa chỉ", seller.address or "")
    page.text(LEFT, 218.0, "Người mua hàng", size=SMALL_PT)
    page.text(LEFT, 232.0, buyer.name, value_piece(BUYER_NAME, buyer.name))
    buyer_code = buyer.tax_code or ""
    english_code(page, 250.0, buyer_code, value_piece(BUYER_TAX_CODE, buyer_code))
    labelled(page, LEFT, 280.0, "Địa chỉ", buyer.address or "")


def english_labels(rng: random.Random) -> tuple[PageDraft, ...]:
    """A bilingual date, labels with English forms, a full grid and the three numbers."""
    inv = draw_invoice(rng, Spec(rows=6, rates=("10%",)))
    page = PageBuilder()
    day = bilingual_date(inv.issue_date)
    centred(page, 96, "HÓA ĐƠN", size=TITLE_PT)
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    right_text(page, RIGHT, 70.0, f"Mẫu số (Form): {inv.form}", form, size=SMALL_PT)
    right_text(page, RIGHT, 84.0, f"Ký hiệu (Series): {inv.serial}", serial, size=SMALL_PT)
    number_label(page, inv, RIGHT, 98.0)
    centred(page, 114, f"Ngày (Date) {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    _english_parties(page, inv)
    cursor = item_table(
        page, 300.0, ENGLISH_GRID, ENGLISH_HEAD, inv.lines, Style.SPACE, rules="full"
    )
    cursor = three_numbers(page, cursor + ROW_PT, inv, Style.SPACE, "VND")
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Số tiền bằng chữ (Amount in words):", capital=True, stop=True
    )
    payment_line(page, LEFT, cursor + ROW_PT)
    signature_block(page, inv, cursor + 3 * ROW_PT, signer=inv.seller.name, valid=True)
    return (page.build(),)


def _framed_party_lines(page: PageBuilder, inv: EInvoice) -> None:
    """The seller's letterhead with its tax code and address, then the buyer under a label."""
    seller = inv.seller
    seller_name_text = f"{seller.name}{SELLER_TAIL}"
    page.text(FRAME_LEFT, 140.0, seller_name_text, value_piece(SELLER_NAME, seller_name_text))
    labelled(page, FRAME_LEFT, 154.0, "Địa chỉ", seller.address or "")
    code = seller.tax_code or ""
    labelled(page, FRAME_LEFT, 168.0, "Mã số thuế", code, value_piece(SELLER_TAX_CODE, code))
    page.text(FRAME_LEFT, WRAPPED_TOP, "Tên đơn vị", size=SMALL_PT)
    buyer = f"{inv.buyer.name}{BUYER_TAIL}"
    first, rest = fit_name(buyer, NAME_WIDTH)
    page.text(VALUE_X, WRAPPED_TOP, first, FieldPiece(BUYER_NAME, buyer, first))
    page.text(VALUE_X, WRAPPED_TOP + ROW_PT, rest)
    buyer_code = inv.buyer.tax_code or ""
    labelled(
        page, FRAME_LEFT, 222.0, "Mã số thuế", buyer_code, value_piece(BUYER_TAX_CODE, buyer_code)
    )
    labelled(page, FRAME_LEFT, 236.0, "Địa chỉ", inv.buyer.address or "")


def two_line_names(rng: random.Random) -> tuple[PageDraft, ...]:
    """A framed page; the buyer's name wraps because it does not fit its column."""
    inv = draw_invoice(rng, Spec(rows=4, rates=("10%",), discount=True))
    page = PageBuilder()
    frame_box(page)
    centred(page, 84, "HÓA ĐƠN", size=TITLE_PT)
    centred(page, 100, "GIÁ TRỊ GIA TĂNG")
    joined_ids(page, inv, FRAME_RIGHT, 84.0)
    number_label(page, inv, FRAME_RIGHT, 98.0)
    centred(page, 116, f"Ngày {date_padded(inv.issue_date)}", date_piece(inv.issue_date))
    _framed_party_lines(page, inv)
    cursor = item_table(
        page,
        258.0,
        FRAME_GRID,
        FRAME_HEAD,
        inv.lines,
        Style.DOT,
        rules="none",
    )
    rows = (
        (
            "Tổng tiền chưa có thuế GTGT",
            money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), Style.DOT),
        ),
        (
            "Tiền thuế GTGT (10%)",
            money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), Style.DOT),
        ),
        ("Tổng cộng tiền thanh toán", money_piece(TOTAL, inv.total, Style.DOT)),
    )
    cursor = total_rows(page, cursor + ROW_PT, 300.0, FRAME_RIGHT, rows)
    cursor = amount_in_words(
        page, inv, cursor + ROW_PT, "Bằng chữ:", capital=False, below=True, x=FRAME_LEFT
    )
    signature_block(
        page, inv, cursor + ROW_PT, signer="", valid=False, left=FRAME_LEFT, right=300.0
    )
    return (page.build(),)


REAL_LAYOUTS_SECOND: Final = (wide_names, english_labels, two_line_names)
