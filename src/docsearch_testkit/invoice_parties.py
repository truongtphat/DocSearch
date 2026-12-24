"""The party blocks of the tuning invoice families (M15-T19): seller and buyer.

A block is a heading (or none, for a letterhead), the name, a person line (buyer only, when the
look asks for one), the tax code, the address and placeholder lines. The seller and the buyer
stand one under the other or in two columns. Values are passed as ``FieldPiece`` so that their
passages are in the placed texts.
"""

from __future__ import annotations

from typing import Final

from docsearch.domain.invoice import EInvoice, Party
from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    SELLER_NAME,
    SELLER_TAX_CODE,
)
from docsearch_testkit.invoice_content import spaced_code
from docsearch_testkit.invoice_look import Extras, Look
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder
from docsearch_testkit.invoice_parts import ROW_PT
from docsearch_testkit.invoice_wordings import Words
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

BLOCK_PT: Final = 9.5
LETTER_PT: Final = 11.0
PARTY_GAP: Final = 10.0
INNER_INDENT: Final = 6.0
BOX_PAD: Final = 12.0
BESIDE_X: Final = 300.0
BESIDE_WIDTH: Final = 234.0
FULL_WIDTH: Final = float(PAGE_RECT.width - 2 * MARGIN)
ADDRESS_SPLIT: Final = ", "
SELLER_EXTRAS: Final = ("lookup", "phone")
BUYER_EXTRAS: Final = ("bank",)


def _text_row(page: PageBuilder, x: float, top: float, text: str) -> float:
    page.text(x, top, text, size=BLOCK_PT)
    return top + ROW_PT


def _field_line(
    page: PageBuilder, look: Look, x: float, top: float, *, label: str, piece: FieldPiece
) -> float:
    """A labelled value: on the label's line when the label is left, else on the line below."""
    if look.label_left:
        page.text(x, top, f"{label} {piece.raw}", piece, size=BLOCK_PT)
        return top + ROW_PT
    page.text(x, top, label, size=BLOCK_PT)
    page.text(x, top + ROW_PT, piece.raw, piece, size=BLOCK_PT)
    return top + 2 * ROW_PT


def _tax_label(words: Words, is_seller: bool) -> str:
    return words.tax if is_seller else words.buyer_tax


def _tax_row(
    page: PageBuilder,
    look: Look,
    words: Words,
    party: Party,
    x: float,
    *,
    top: float,
    is_seller: bool,
) -> float:
    """The tax code: the passage is the code, plain or with spaced digits; a personal buyer
    has none and the line says so."""
    label = _tax_label(words, is_seller)
    if party.tax_code is None:
        return _text_row(page, x, top, f"{label} không có")
    raw = spaced_code(party.tax_code) if look.tax_spaced else party.tax_code
    name = SELLER_TAX_CODE if is_seller else BUYER_TAX_CODE
    piece = FieldPiece(name, party.tax_code, raw)
    return _field_line(page, look, x, top, label=label, piece=piece)


def _labelled(label: str, text: str) -> str:
    """The text after its label; a wording with no address label prints the text alone."""
    return f"{label} {text}" if label else text


def _address_texts(look: Look, words: Words, address: str) -> list[str]:
    if not (look.wrapped_address or look.parties == "beside"):
        return [_labelled(words.address, address)]
    head, _, rest = address.partition(ADDRESS_SPLIT)
    return [_labelled(words.address, f"{head},"), rest]


def _extra_texts(words: Words, extras: tuple[str, ...]) -> list[str]:
    """Placeholder lines of the distractors; XXXX stands for every digit, nothing is real."""
    texts = {
        "lookup": f"{words.lookup} XXXXXXXXXXXX",
        "phone": f"{words.phone} XXXX XXXX",
        "bank": f"{words.bank} XXXXXXXXXX",
    }
    return [texts[name] for name in extras]


def _name_label(words: Words, party: Party, is_seller: bool) -> str:
    """The label of the name line; a personal buyer's name is a person, so its label says so."""
    if is_seller:
        return words.seller_name
    if party.tax_code is None and words.buyer_person:
        return words.buyer_person
    return words.buyer_name


def _name_rows(
    page: PageBuilder,
    look: Look,
    words: Words,
    party: Party,
    extras: Extras,
    *,
    spec: tuple[str, bool],
    frame: tuple[float, float],
) -> float:
    """Heading, the buyer's person line (when the look has one) and the name line; returns
    the next free height."""
    heading, is_seller = spec
    inner, top = frame
    name = SELLER_NAME if is_seller else BUYER_NAME
    piece = FieldPiece(name, party.name, party.name)
    if is_seller and look.seller_head == "letterhead":
        page.text(inner, top, party.name, piece, size=LETTER_PT)
        return top + ROW_PT
    if is_seller and look.seller_head == "inline":
        page.text(inner, top, f"{heading} {party.name}", piece, size=BLOCK_PT)
        return top + ROW_PT
    cursor = _text_row(page, inner, top, heading) if heading else top
    if not is_seller and look.person_line:
        cursor = _person_row(page, look, words, extras, x=inner, top=cursor)
    label = _name_label(words, party, is_seller)
    return _field_line(page, look, inner, cursor, label=label, piece=piece)


def _person_row(
    page: PageBuilder, look: Look, words: Words, extras: Extras, *, x: float, top: float
) -> float:
    """The buyer's person line of a family that has one: a person, or none."""
    if look.person_line == "name":
        return _text_row(page, x, top, f"{words.buyer_person} {extras.person}")
    return _text_row(page, x, top, words.buyer_person)


def _block(
    page: PageBuilder,
    look: Look,
    words: Words,
    party: Party,
    spec: tuple[str, bool, tuple[str, ...]],
    *,
    frame: tuple[float, float, float],
    extras: Extras,
) -> float:
    """One party block; ``spec`` is (heading, is_seller, placeholders) and ``frame`` is
    (x, top, width). Returns the baseline after the last line."""
    heading, is_seller, placeholders = spec
    x, top, width = frame
    inner = x + (INNER_INDENT if look.boxed else 0.0)
    cursor = _name_rows(
        page, look, words, party, extras, spec=(heading, is_seller), frame=(inner, top)
    )
    cursor = _tax_row(page, look, words, party, inner, top=cursor, is_seller=is_seller)
    for text in _address_texts(look, words, party.address or ""):
        cursor = _text_row(page, inner, cursor, text)
    for text in _extra_texts(words, placeholders):
        cursor = _text_row(page, inner, cursor, text)
    if look.boxed:
        page.box(x, top - BOX_PAD, x + width, cursor + 4.0)
        return cursor + 4.0 + ROW_PT / 2
    return cursor


def parties(page: PageBuilder, look: Look, inv: EInvoice, extras: Extras, top: float) -> float:
    """Seller and buyer, beside each other or one under the other; returns the next height."""
    words = look.words
    seller = (words.seller, True, tuple(d for d in look.distractors if d in SELLER_EXTRAS))
    buyer = (words.buyer, False, tuple(d for d in look.distractors if d in BUYER_EXTRAS))
    if look.parties == "beside":
        left = _block(
            page,
            look,
            words,
            inv.seller,
            seller,
            frame=(MARGIN, top, BESIDE_WIDTH),
            extras=extras,
        )
        right = _block(
            page,
            look,
            words,
            inv.buyer,
            buyer,
            frame=(BESIDE_X, top, BESIDE_WIDTH),
            extras=extras,
        )
        return max(left, right)
    bottom = _block(
        page, look, words, inv.seller, seller, frame=(MARGIN, top, FULL_WIDTH), extras=extras
    )
    return _block(
        page,
        look,
        words,
        inv.buyer,
        buyer,
        frame=(MARGIN, bottom + PARTY_GAP, FULL_WIDTH),
        extras=extras,
    )
