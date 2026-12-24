"""The figures and closing parts of the tuning invoice families (M15-T19).

Subtotal, VAT and total (in rows, at the right, or one line per VAT rate), the currency line
(or, without one, the marker after the total), the amount in words, the payment method, the
signature block and the provider line at the foot of the page. The values come from the drawn
invoice; the optional parts that are not fields come from ``draw_extras``, drawn once.
"""

from __future__ import annotations

import random
from datetime import timedelta
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.einvoice_build import PERSON_NAMES, SELLER_NAMES
from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    CURRENCY,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import (
    Style,
    date_slash,
    drawn,
    failing_tax_code,
    money,
)
from docsearch_testkit.invoice_look import CURRENCY_OF_MARKER, Extras, Look
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, fitting_size
from docsearch_testkit.invoice_parts import DEFAULT_COLUMNS, ROW_PT, amount_text, right_text
from docsearch_testkit.invoice_wordings import (
    PAYMENT,
    PROVIDER,
    SIGN_BUYER,
    SIGN_HINT,
    SIGN_SELLER,
    SIGNED_BY,
    SIGNED_ON,
    Words,
)
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

RIGHT_EDGE: Final = float(PAGE_RECT.width - MARGIN)
FULL_WIDTH: Final = float(PAGE_RECT.width - 2 * MARGIN)
BESIDE_X: Final = 300.0
SIGN_X: Final = 300.0
SIGN_WIDTH: Final = 239.0
SMALL_PT: Final = 8.5
FOOTER_Y: Final = 770.0
MAX_SIGN_DAYS: Final = 5


def draw_extras(look: Look, inv: EInvoice, rng: random.Random) -> Extras:
    """The person, the signing day and the provider of one document, drawn from ``rng``."""
    others = [name for name in SELLER_NAMES if name != inv.seller.name]
    sign_day = inv.issue_date + timedelta(days=rng.randint(1, MAX_SIGN_DAYS))
    return Extras(
        person=rng.choice(PERSON_NAMES),
        sign_day=sign_day,
        provider=rng.choice(others),
        provider_tax=failing_tax_code(rng),
    )


def _rate_rows(page: PageBuilder, inv: EInvoice, top: float) -> float:
    """One line per VAT rate: the rate and its VAT on the same line."""
    cursor = top
    for summary in inv.rate_summaries:
        vat = ""
        if summary.vat_amount is not None:
            vat = f"  Tiền thuế GTGT: {money(summary.vat_amount, Style.DOT)}"
        text = f"Thuế suất GTGT: {summary.vat_rate}{vat}"
        page.text(MARGIN, cursor, text, size=BODY_PT)
        cursor += ROW_PT
    return cursor


def _total_pieces(look: Look, name: str, value: Decimal, raw: str) -> tuple[FieldPiece, ...]:
    """The field of a total, and the currency field when the marker is its only currency."""
    pieces = (FieldPiece(name, value, raw),)
    marker = look.marker
    if name != TOTAL or look.currency_line or marker not in CURRENCY_OF_MARKER:
        return pieces
    return (*pieces, FieldPiece(CURRENCY, CURRENCY_OF_MARKER[marker], marker))


def _total_rows(page: PageBuilder, look: Look, inv: EInvoice, top: float) -> float:
    """Subtotal, VAT and total: label at the name column ("rows") or at the right half."""
    words: Words = look.words
    label_x = DEFAULT_COLUMNS.name if look.totals == "rows" else BESIDE_X
    rows = (
        (words.subtotal, SUBTOTAL, drawn(inv.subtotal, "subtotal")),
        (words.vat, VAT_TOTAL, drawn(inv.vat_total, "VAT total")),
        (words.total, TOTAL, inv.total),
    )
    cursor = top
    for label, name, value in rows:
        raw = amount_text(value, look.style, look.marker)
        page.text(label_x, cursor, label, size=BODY_PT)
        pieces = _total_pieces(look, name, value, raw)
        right_text(page, RIGHT_EDGE, cursor, raw, *pieces)
        cursor += ROW_PT
    return cursor


def _words_line(page: PageBuilder, look: Look, words: Words, inv: EInvoice, top: float) -> None:
    """The amount in words; its passage is the words as printed, the full stop sits outside."""
    spoken = drawn(inv.total_in_words, "words")
    shown = spoken[:1].upper() + spoken[1:] if look.words_capital else spoken
    tail = "." if look.words_period else ""
    text = f"{words.words} {shown}{tail}"
    size = fitting_size(text, FULL_WIDTH, BODY_PT)
    page.text(MARGIN, top, text, FieldPiece(AMOUNT_IN_WORDS, spoken, shown), size=size)


def totals(page: PageBuilder, look: Look, inv: EInvoice, top: float) -> float:
    """The figures, the currency line, the words and the payment line; returns the next height."""
    words = look.words
    cursor = _rate_rows(page, inv, top) if look.totals == "per_rate" else top
    cursor = _total_rows(page, look, inv, cursor) + ROW_PT / 2
    if look.currency_line:
        currency = FieldPiece(CURRENCY, inv.currency, inv.currency)
        page.text(MARGIN, cursor, f"{words.currency} {inv.currency}", currency, size=BODY_PT)
        cursor += ROW_PT
    _words_line(page, look, words, inv, cursor)
    cursor += ROW_PT
    if look.payment:
        page.text(MARGIN, cursor, f"{PAYMENT} TM/CK", size=BODY_PT)
        cursor += ROW_PT
    return cursor


def _signature(page: PageBuilder, look: Look, inv: EInvoice, extras: Extras, top: float) -> float:
    """Buyer and seller under the figures; the seller's side names the signer when asked."""
    page.text(MARGIN, top, SIGN_BUYER, size=BODY_PT)
    page.text(SIGN_X, top, SIGN_SELLER, size=BODY_PT)
    page.text(MARGIN, top + ROW_PT, SIGN_HINT, size=SMALL_PT)
    page.text(SIGN_X, top + ROW_PT, SIGN_HINT, size=SMALL_PT)
    cursor = top + 2 * ROW_PT
    if look.signed:
        signer = f"{SIGNED_BY} {inv.seller.name}"
        size = fitting_size(signer, SIGN_WIDTH, BODY_PT, smallest=7.0)
        page.text(SIGN_X, cursor, signer, size=size)
        page.text(SIGN_X, cursor + ROW_PT, f"{SIGNED_ON} {date_slash(extras.sign_day)}")
        cursor += 2 * ROW_PT
    return cursor


def _provider(page: PageBuilder, extras: Extras) -> None:
    """The e-invoice provider at the foot of the page: another company, another tax code."""
    text = f"{PROVIDER} {extras.provider}  MST: {extras.provider_tax}"
    size = fitting_size(text, FULL_WIDTH, SMALL_PT, smallest=7.0)
    page.text(MARGIN, FOOTER_Y, text, size=size)


def closing(page: PageBuilder, look: Look, inv: EInvoice, extras: Extras, top: float) -> float:
    """The signature block (when the look has one) and the provider line (when it has one)."""
    cursor = _signature(page, look, inv, extras, top) if look.signature else top
    if look.provider:
        _provider(page, extras)
    return cursor
