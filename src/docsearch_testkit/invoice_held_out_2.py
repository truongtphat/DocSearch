"""Held-out invoice layouts, part one (M15-T31), and the placement helpers the others share.

Measured only: rule code never reads these modules (guard test ``test_held_out_guard``).
"""

from __future__ import annotations

import random
from decimal import Decimal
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
    date_slash,
    date_words,
    draw_invoice,
    drawn,
    spaced_code,
    without_zeros,
)
from docsearch_testkit.invoice_look import CURRENCY_OF_MARKER
from docsearch_testkit.invoice_page import (
    BODY_PT,
    FieldPiece,
    PageBuilder,
    PageDraft,
    fitting_size,
    text_width,
)
from docsearch_testkit.invoice_parts import (
    ROW_PT,
    Columns,
    amount_text,
    item_rows,
    right_text,
    table_header,
)
from docsearch_testkit.invoice_real_parts import REAL_CURRENCY_OF_MARKER
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

RIGHT: Final = float(PAGE_RECT.width - MARGIN)
FULL_WIDTH: Final = RIGHT - MARGIN
# Every marker printed after an amount, with the code it names (the union of the two tables).
MARKER_CODES: Final[dict[str, str]] = {**CURRENCY_OF_MARKER, **REAL_CURRENCY_OF_MARKER}
LABEL_PT: Final = 9.5
VALUE_PT: Final = 10.0
SMALL_PT: Final = 8.5
TABLE_PT: Final = 9.0
VALUE_X: Final = 185.0
ITEM_HEAD: Final = ("STT", "Tên hàng hóa, dịch vụ", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền")
ITEM_COLUMNS: Final = Columns(no=56, name=84, unit=290, qty=340, price=400, amount=470)
SIDE_X: Final = 300.0
SIDE_WIDTH: Final = 230.0
SIDE_HEAD: Final = ("STT", "Tên hàng", "SL", "Đơn giá", "Thành tiền")
SIDE_COLUMNS: Final = Columns(no=56, name=84, unit=None, qty=300, price=370, amount=450)


def labelled(
    page: PageBuilder,
    top: float,
    label: str,
    value: str,
    *fields: FieldPiece,
    x: float = VALUE_X,
) -> None:
    """A label at the left margin and its value at ``x``; the value shrinks to fit the line."""
    page.text(MARGIN, top, label, size=LABEL_PT)
    page.text(x, top, value, *fields, size=fitting_size(value, RIGHT - x, VALUE_PT))


def centred(
    page: PageBuilder, baseline: float, text: str, size: float, *fields: FieldPiece
) -> None:
    """A line of text centred on the page."""
    x = (PAGE_RECT.width - text_width(text, size)) / 2
    page.text(x, baseline, text, *fields, size=size)


def numbers_right(page: PageBuilder, inv: EInvoice, top: float, *, right: float = RIGHT) -> None:
    """Form, serial, number and date, one line each, every line ending at ``right``."""
    number = without_zeros(inv.number)
    day = date_words(inv.issue_date)
    rows = (
        (f"Mẫu số: {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form)),
        (f"Ký hiệu: {inv.serial}", FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)),
        (f"Số: {number}", FieldPiece(INVOICE_NUMBER, number, number)),
        (day, FieldPiece(ISSUE_DATE, inv.issue_date, day)),
    )
    for index, (text, piece) in enumerate(rows):
        right_text(page, right, top + index * ROW_PT, text, piece)


def currency_piece(name: str, marker: str) -> tuple[FieldPiece, ...]:
    """The currency of a total whose marker names one (once per document: on the total only)."""
    code = MARKER_CODES.get(marker)
    if name != TOTAL or code is None:
        return ()
    return (FieldPiece(CURRENCY, code, marker),)


def amount_rows(
    page: PageBuilder,
    inv: EInvoice,
    *,
    label_x: float,
    right: float,
    style: Style,
    marker: str,
    labels: tuple[str, str, str],
    top: float,
) -> float:
    """Subtotal, VAT and total, one line each; returns the baseline after the last line."""
    rows: tuple[tuple[str, str, Decimal], ...] = (
        (labels[0], SUBTOTAL, drawn(inv.subtotal, "subtotal")),
        (labels[1], VAT_TOTAL, drawn(inv.vat_total, "VAT total")),
        (labels[2], TOTAL, inv.total),
    )
    cursor = top
    for label, name, value in rows:
        raw = amount_text(value, style, marker)
        page.text(label_x, cursor, label, size=LABEL_PT)
        pieces = (FieldPiece(name, value, raw), *currency_piece(name, marker))
        right_text(page, right, cursor, raw, *pieces, size=VALUE_PT)
        cursor += ROW_PT
    return cursor


def words_line(page: PageBuilder, label: str, words: str, top: float, *, tail: str = "") -> None:
    """The amount in words after its label; the passage is the words, the tail sits outside."""
    text = f"{label} {words}{tail}"
    page.text(
        MARGIN,
        top,
        text,
        FieldPiece(AMOUNT_IN_WORDS, words, words),
        size=fitting_size(text, FULL_WIDTH, BODY_PT),
    )


def _party_block(
    page: PageBuilder,
    top: float,
    labels: tuple[str, str, str],
    party: Party,
    fields: tuple[str, str],
) -> float:
    """Name, tax code and address, each on its own line; returns the next free baseline."""
    name_label, tax_label, address_label = labels
    name_field, tax_field = fields
    tax = drawn(party.tax_code, "tax code")
    spaced = spaced_code(tax)
    labelled(page, top, name_label, party.name, FieldPiece(name_field, party.name, party.name))
    labelled(page, top + ROW_PT, tax_label, spaced, FieldPiece(tax_field, tax, spaced))
    labelled(page, top + 2 * ROW_PT, address_label, party.address or "")
    return top + 3 * ROW_PT


def draw_01(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 01 (measured only)."""
    inv = draw_invoice(rng, Spec(rows=5, rates=("10%",)))
    page = PageBuilder()
    page.box(MARGIN, 60.0, MARGIN + 110.0, 120.0)
    page.text(MARGIN + 34.0, 96.0, "LOGO", size=SMALL_PT)
    right_text(page, RIGHT, 84.0, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", size=12.0)
    numbers_right(page, inv, 104.0)
    page.rule(MARGIN, 166.0, RIGHT)
    cursor = _party_block(
        page,
        186.0,
        ("Đơn vị bán hàng:", "Mã số thuế:", "Địa chỉ:"),
        inv.seller,
        (SELLER_NAME, SELLER_TAX_CODE),
    )
    cursor = _party_block(
        page,
        cursor + ROW_PT,
        ("Họ tên người mua:", "Mã số thuế:", "Địa chỉ:"),
        inv.buyer,
        (BUYER_NAME, BUYER_TAX_CODE),
    )
    head = table_header(page, cursor + ROW_PT, ITEM_COLUMNS, ITEM_HEAD)
    below = item_rows(page, head, inv.lines, Style.DOT, ITEM_COLUMNS)
    cursor = amount_rows(
        page,
        inv,
        label_x=300.0,
        right=RIGHT,
        style=Style.COMMA,
        marker="VND",
        labels=("Cộng tiền hàng", "Tiền thuế GTGT", "Tổng tiền thanh toán"),
        top=below + ROW_PT,
    )
    words_line(page, "Số tiền bằng chữ:", drawn(inv.total_in_words, "words"), cursor + ROW_PT)
    return (page.build(),)


def _side_party(page: PageBuilder, x: float, top: float, party: Party, *, is_seller: bool) -> float:
    """One party block of layout 02 (measured only)."""
    name_field = SELLER_NAME if is_seller else BUYER_NAME
    tax_field = SELLER_TAX_CODE if is_seller else BUYER_TAX_CODE
    heading = "ĐƠN VỊ BÁN HÀNG" if is_seller else "NGƯỜI MUA HÀNG"
    tax = drawn(party.tax_code, "tax code")
    page.text(x, top, heading, size=SMALL_PT)
    name_size = fitting_size(party.name, SIDE_WIDTH, BODY_PT)
    page.text(
        x,
        top + ROW_PT,
        party.name,
        FieldPiece(name_field, party.name, party.name),
        size=name_size,
    )
    tax_text = f"Mã số thuế: {tax}"
    page.text(x, top + 2 * ROW_PT, tax_text, FieldPiece(tax_field, tax, tax), size=SMALL_PT)
    head, sep, rest = (party.address or "").partition(", ")
    page.text(x, top + 3 * ROW_PT, f"Địa chỉ: {head}{sep.rstrip()}", size=SMALL_PT)
    if rest:
        page.text(x, top + 4 * ROW_PT, rest, size=SMALL_PT)
    return top + 5 * ROW_PT


def _boxed_totals(page: PageBuilder, inv: EInvoice, top: float) -> float:
    """The totals block of layout 02; returns the baseline after the block."""
    cursor = amount_rows(
        page,
        inv,
        label_x=310.0,
        right=RIGHT - 8.0,
        style=Style.SPACE,
        marker="đ",
        labels=("Cộng tiền hàng", "Thuế GTGT", "Tổng thanh toán"),
        top=top,
    )
    page.box(SIDE_X, top - 12.0, RIGHT, cursor + 2.0)
    return cursor


def draw_02(rng: random.Random) -> tuple[PageDraft, ...]:
    """Held-out layout 02 (measured only)."""
    inv = draw_invoice(rng, Spec(rows=4, rates=("10%", "5%")))
    page = PageBuilder()
    centred(page, 84.0, "HÓA ĐƠN BÁN HÀNG", 13.0)
    centred(page, 100.0, "SALES INVOICE", SMALL_PT)
    number = without_zeros(inv.number)
    page.text(MARGIN, 124.0, f"Mẫu số: {inv.form}", FieldPiece(INVOICE_FORM, inv.form, inv.form))
    page.text(
        200.0,
        124.0,
        f"Ký hiệu: {inv.serial}",
        FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial),
    )
    page.text(360.0, 124.0, f"Số: {number}", FieldPiece(INVOICE_NUMBER, number, number))
    day = date_slash(inv.issue_date)
    page.text(MARGIN, 140.0, f"Ngày lập: {day}", FieldPiece(ISSUE_DATE, inv.issue_date, day))
    left = _side_party(page, MARGIN, 168.0, inv.seller, is_seller=True)
    bottom = _side_party(page, SIDE_X, 168.0, inv.buyer, is_seller=False)
    head = table_header(page, max(left, bottom) + ROW_PT, SIDE_COLUMNS, SIDE_HEAD)
    below = item_rows(page, head, inv.lines, Style.SPACE, SIDE_COLUMNS)
    cursor = _boxed_totals(page, inv, below + ROW_PT)
    words = drawn(inv.total_in_words, "words").upper()
    words_line(page, "BẰNG CHỮ:", words, cursor + ROW_PT)
    return (page.build(),)
