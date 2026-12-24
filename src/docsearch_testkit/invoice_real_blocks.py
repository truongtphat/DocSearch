"""Blocks that every realistic invoice shows (M15-T32, fix round 1).

The law asks for certain contents on every invoice: the title, the form, serial and number, the
date, both parties with their tax codes and addresses, the totals, the amount in words and a
signature block. The families vary the form of each block, never whether it stands on the page.
Values come from the drawn invoice; nothing here decides a sum or a word. Content is never logged.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from docsearch.domain.invoice import EInvoice, Party
from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
)
from docsearch_testkit.invoice_content import drawn
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, text_width
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    SMALL_PT,
    labelled,
)
from docsearch_testkit.invoice_wordings import PAYMENT, SIGN_BUYER, SIGN_HINT, SIGN_SELLER
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

FRAME_INSET: Final = 10.0
FRAME_LEFT: Final = float(MARGIN) + FRAME_INSET
FRAME_RIGHT: Final = float(PAGE_RECT.width - MARGIN) - FRAME_INSET
SIGN_X: Final = 300.0
SIGN_DAYS: Final = 2
NAME_WIDTH: Final = 200.0
LOOKUP_SITE: Final = "tracuu.thunghiem.example"
LOOKUP_CODE: Final = "7K2Q9M4X1P"
SIGNATURE_VALID: Final = "Signature Valid"
SIGNED_BY: Final = "Ký bởi:"
SIGNED_DAY: Final = "Ký ngày:"
WORDS_GAP: Final = 8.0


def frame_box(page: PageBuilder) -> None:
    """A frame round the whole page, on the margins."""
    page.box(
        float(MARGIN),
        float(MARGIN),
        float(PAGE_RECT.width - MARGIN),
        float(PAGE_RECT.height - MARGIN),
    )


def joined_ids(page: PageBuilder, inv: EInvoice, right: float, top: float) -> None:
    """Form and serial on one line, "Mẫu số - Ký hiệu: 1C26TAB", ending at ``right``."""
    form = FieldPiece(INVOICE_FORM, inv.form, inv.form)
    serial = FieldPiece(INVOICE_SERIAL, inv.serial, inv.serial)
    right_text(
        page, right, top, f"Mẫu số - Ký hiệu: {inv.form}{inv.serial}", form, serial, size=SMALL_PT
    )


def number_label(page: PageBuilder, inv: EInvoice, right: float, top: float) -> None:
    """The number with its label before it, "Số (No.) 00000123", ending at ``right``."""
    number = FieldPiece(INVOICE_NUMBER, inv.number, inv.number)
    right_text(page, right, top, f"Số (No.) {inv.number}", number, size=SMALL_PT)


def party_block(  # noqa: PLR0917 - a party needs its page, column, line, label, party and roles
    page: PageBuilder,
    x: float,
    top: float,
    label: str,
    party: Party,
    roles: tuple[str, str],
    *,
    tax: bool = True,
) -> float:
    """A label beside the name, then the tax code and the address, each under the last.

    ``roles`` are the field names of the name and of the tax code. Returns the next baseline.
    """
    name_field, tax_field = roles
    labelled(page, x, top, label, party.name, FieldPiece(name_field, party.name, party.name))
    cursor = top + ROW_PT
    if tax:
        code = party.tax_code or ""
        labelled(page, x, cursor, "Mã số thuế", code, FieldPiece(tax_field, code, code))
        cursor += ROW_PT
    labelled(page, x, cursor, "Địa chỉ", party.address or "")
    return cursor + ROW_PT


def fit_name(text: str, width: float) -> tuple[str, str]:
    """Cut a name where the first line stops fitting ``width``: (first line, rest).

    A name that fits is not cut: the rest is then empty and the name keeps its field.
    """
    words = text.split(" ")
    first = words[0]
    index = 1
    while index < len(words) and text_width(f"{first} {words[index]}", BODY_PT) <= width:
        first = f"{first} {words[index]}"
        index += 1
    return first, " ".join(words[index:])


def amount_in_words(
    page: PageBuilder,
    inv: EInvoice,
    top: float,
    label: str,
    *,
    capital: bool,
    stop: bool = False,
    below: bool = False,
    x: float = LEFT,
) -> float:
    """The label of the amount in words and the words: beside the label, or under it.

    ``capital`` writes the first letter in capitals; ``stop`` adds a full stop that is not part
    of the passage. Returns the next baseline.
    """
    words = drawn(inv.total_in_words, "words")
    shown = words[:1].upper() + words[1:] if capital else words
    text = f"{shown}." if stop else shown
    piece = FieldPiece(AMOUNT_IN_WORDS, words, shown)
    page.text(x, top, label, size=SMALL_PT)
    if below:
        page.text(x, top + ROW_PT, text, piece)
        return top + 2 * ROW_PT
    value_x = x + text_width(label, SMALL_PT) + WORDS_GAP
    page.text(value_x, top, text, piece)
    return top + ROW_PT


def payment_line(page: PageBuilder, x: float, top: float) -> None:
    """The form of payment, "Hình thức thanh toán: TM/CK"."""
    page.text(x, top, f"{PAYMENT} TM/CK", size=SMALL_PT)


def lookup_line(page: PageBuilder, x: float, top: float) -> None:
    """Where to look the invoice up: a site and a code, both fictional."""
    page.text(x, top, f"Tra cứu tại: {LOOKUP_SITE} Mã tra cứu: {LOOKUP_CODE}", size=SMALL_PT)


def signature_block(
    page: PageBuilder,
    inv: EInvoice,
    top: float,
    *,
    signer: str,
    valid: bool,
    left: float = LEFT,
    right: float = SIGN_X,
) -> float:
    """The buyer and the seller under their captions; a valid signature names the signer and a
    signing day that may differ from the issue day. Returns the next baseline."""
    page.text(left, top, SIGN_BUYER, size=SMALL_PT)
    page.text(right, top, SIGN_SELLER, size=SMALL_PT)
    page.text(left, top + ROW_PT, SIGN_HINT, size=SMALL_PT)
    page.text(right, top + ROW_PT, SIGN_HINT, size=SMALL_PT)
    cursor = top + 2 * ROW_PT
    if not valid:
        return cursor + ROW_PT
    signed_day = inv.issue_date + timedelta(days=SIGN_DAYS)
    page.text(right, cursor, SIGNATURE_VALID, size=SMALL_PT)
    page.text(right, cursor + ROW_PT, f"{SIGNED_BY} {signer}", size=SMALL_PT)
    page.text(right, cursor + 2 * ROW_PT, f"{SIGNED_DAY} {signed_day:%d/%m/%Y}", size=SMALL_PT)
    return cursor + 3 * ROW_PT


def value_piece(name: str, value: str) -> FieldPiece:
    """A field whose passage is the whole text, which is its value."""
    return FieldPiece(name, value, value)
