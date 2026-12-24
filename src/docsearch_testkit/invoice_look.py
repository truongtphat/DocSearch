"""The look of a tuning invoice family (M15-T19): arrangement, wording and the optional parts.

A ``Look`` is frozen data: the wording set, where the parties and the totals stand, which
optional parts are printed (signature, payment method, provider line, column numbers) and how
the figures are written. ``invoice_layouts_draw.render`` turns a look and a drawn invoice into
pages. Each optional part of a family is fixed in its look, so every draw of the family shows
it (the feature tags in ``invoice_layouts`` are checked for every draw).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from docsearch_testkit.invoice_content import Style
from docsearch_testkit.invoice_wordings import HEAD, Words

CURRENCY_OF_MARKER: Final[dict[str, str]] = {"đ": "VND", "VNĐ": "VND", "VND": "VND", "USD": "USD"}


@dataclass(frozen=True, slots=True)
class Look:
    """The arrangement and wording of one tuning family.

    Attributes:
        words: The wording set (labels) of the family.
        parties: "above" (buyer under seller) or "beside" (two columns).
        label_left: True when the label is on the value's line, False when it is above.
        boxed: Rectangles around the party blocks and a rule under the table heading.
        seller_head: "heading" (a line with the seller heading, then the name line), "inline"
            (the name on the heading line) or "letterhead" (the name alone at the top).
        ids: "line" (three texts on one line), "stacked" (right edge) or "box" (in a box).
        joined_serial: Form and serial written as one value, e.g. "1C26TAA".
        zeros: The invoice number is written with its leading zeros.
        date: "words", "words_bilingual", "slash" (with the date label) or "bilingual".
        totals: "rows" (last table rows), "block" (at the right) or "per_rate" (one line per
            VAT rate, then the block).
        style: How amounts are written.
        marker: Currency marker after amounts; empty for none.
        currency_line: True when the currency is printed on its own line.
        tax_spaced: Digits of the tax codes written with spaces.
        distractors: "lookup" and "phone" (seller block), "bank" (buyer block) placeholders.
        two_pages: The totals and the closing parts start on a second page.
        old_form: The three-part paper form number and serial, drawn per document.
        wrapped_address: The address is split over two lines at its first comma.
        numbers_right: Amounts and quantities end at their column edge.
        unit_column: The table has a unit column.
        column_numbers: A row "1 2 3 4 5 6 = 4 x 5" stands under the table heading.
        signature: The signature block (buyer and seller, "ghi rõ họ tên") after the totals.
        signed: The seller block of the signature names the signer and a signing day.
        payment: The payment method line "TM/CK" after the words.
        provider: A line at the foot of the page names the e-invoice provider and its tax code.
        person_line: The buyer's person line: "name" (a person), "empty" (no person) or "".
        words_capital: The amount in words starts with a capital letter.
        words_period: A full stop follows the amount in words (outside its passage).
        head: The column names of the item table (the Vietnamese heading unless a look says
            otherwise).
    """

    words: Words
    parties: str = "above"
    label_left: bool = True
    boxed: bool = False
    seller_head: str = "heading"
    ids: str = "line"
    joined_serial: bool = False
    zeros: bool = True
    date: str = "words"
    totals: str = "rows"
    style: Style = Style.DOT
    marker: str = ""
    currency_line: bool = True
    tax_spaced: bool = False
    distractors: tuple[str, ...] = ()
    two_pages: bool = False
    old_form: bool = False
    wrapped_address: bool = False
    numbers_right: bool = False
    unit_column: bool = True
    column_numbers: bool = False
    signature: bool = False
    signed: bool = False
    payment: bool = False
    provider: bool = False
    person_line: str = ""
    words_capital: bool = False
    words_period: bool = False
    head: tuple[str, ...] = HEAD


@dataclass(frozen=True, slots=True)
class Extras:
    """The values of the optional parts that are not invoice fields: drawn once per document."""

    person: str
    sign_day: date
    provider: str
    provider_tax: str
