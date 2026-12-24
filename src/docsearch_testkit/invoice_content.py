"""Values and families of the synthetic invoices (M15-T19).

Values come from the public builders of ``einvoice_build`` (names, addresses, items, lines,
``assemble``, amount words), so sums and words are right. One change: every company tax code
fails the official checksum (the check digit is moved by one). A personal buyer has no tax
code. ``InvoiceFamily`` ties a layout function to its split, its document type and the
features it shows (``tags``). Nothing here draws; ``invoice_page`` draws.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Final, NamedTuple

from docsearch.domain.document_fields import DocumentType
from docsearch.domain.invoice import EInvoice, InvoiceLine, Party
from docsearch.text.tax_code import check_digit
from docsearch_testkit.einvoice_build import (
    ADDRESSES,
    BUYER_NAMES,
    ITEMS,
    PERSON_NAMES,
    SELLER_NAMES,
    Head,
    assemble,
    authority_code,
    discount_line,
    line,
    quantize_amount,
    random_serial,
)
from docsearch_testkit.field_truth import Split, TruthField
from docsearch_testkit.invoice_page import PageDraft

MIN_ROWS: Final = 1
MAX_ROWS: Final = 12
ISSUE_FIRST: Final = date(2026, 1, 1)
ISSUE_SPAN_DAYS: Final = 365
EXCHANGE_RATE: Final = Decimal(25_000)
DISCOUNT_SHARE: Final = Decimal("0.05")
MAX_DIGITS: Final = 6
OLD_FORM_DIGITS: Final = 7
PADDED_WIDTH: Final = 8


class OldPaper(NamedTuple):
    """The three-part paper form of the old invoices: form, serial and the year of the serial."""

    form: str
    serial: str
    year: int


OLD_PAPERS: Final[tuple[OldPaper, ...]] = (
    OldPaper("01GTKT0/001", "AB/19E", 2019),
    OldPaper("01GTKT3/002", "KT/20P", 2020),
)


class Style(StrEnum):
    """How an amount is written: thousands with dots, with commas, or with decimals (foreign)."""

    DOT = "dot"
    COMMA = "comma"
    SPACE = "space"
    FOREIGN = "foreign"


@dataclass(frozen=True, slots=True)
class Spec:
    """What the invoice contains: item rows, VAT rates, currency and the rarer parts."""

    rows: int = 4
    rates: tuple[str, ...] = ("10%",)
    currency: str = "VND"
    discount: bool = False
    personal_buyer: bool = False
    branch: bool = False
    number_digits: int = 0
    year: int | None = None


@dataclass(frozen=True, slots=True)
class InvoiceDraft:
    """One invoice before it is written: its family, split, type and finished pages."""

    family: str
    split: Split
    doc_type: DocumentType | None
    pages: tuple[PageDraft, ...]

    def fields(self) -> tuple[TruthField, ...]:
        """The truth of every field, with the 1-based page where its passage starts."""
        return tuple(
            TruthField(item.name, item.value, item.raw, number, item.index)
            for number, page in enumerate(self.pages, start=1)
            for placed in page.texts
            for item in placed.fields
        )


Layout = Callable[[random.Random], tuple[PageDraft, ...]]


@dataclass(frozen=True, slots=True)
class InvoiceFamily:
    """A family: its name, split, document type, feature tags and the layout function."""

    name: str
    split: Split
    doc_type: DocumentType | None
    tags: frozenset[str]
    layout: Layout

    def draft(self, rng: random.Random) -> InvoiceDraft:
        """Draw one document of the family from ``rng``."""
        return InvoiceDraft(self.name, self.split, self.doc_type, self.layout(rng))


def failing_tax_code(rng: random.Random, branch: bool = False) -> str:
    """A company tax code whose check digit is wrong; ``branch`` adds "-001"."""
    prefix = str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(8))
    digit = check_digit(prefix)
    wrong = 0 if digit is None else (digit + 1) % 10
    code = f"{prefix}{wrong}"
    return f"{code}-001" if branch else code


def money(value: Decimal, style: Style) -> str:
    """An amount without its currency marker, in the style of the layout."""
    if style is Style.FOREIGN:
        return f"{value:,.2f}"
    text = f"{int(value):,}"
    if style is Style.DOT:
        return text.replace(",", ".")
    return text.replace(",", " ") if style is Style.SPACE else text


def date_words(day: date) -> str:
    """The date in words: "Ngày 05 tháng 03 năm 2026"."""
    return f"Ngày {day.day:02d} tháng {day.month:02d} năm {day.year}"


def date_words_bilingual(day: date) -> str:
    """The date in words with the English words in brackets, as bilingual invoices print it."""
    return f"Ngày (Date) {day.day:02d} tháng (month) {day.month:02d} năm (year) {day.year}"


def date_slash(day: date) -> str:
    """The date with slashes: "05/03/2026"."""
    return f"{day.day:02d}/{day.month:02d}/{day.year}"


def date_dashes(day: date) -> str:
    """The date with dashes and no leading zero on the day: "5-3-2026"."""
    return f"{day.day}-{day.month:02d}-{day.year}"


def date_short_words(day: date) -> str:
    """The date in words without the word "Ngày": "5 tháng 3 năm 2026"."""
    return f"{day.day} tháng {day.month} năm {day.year}"


def _issue_day(rng: random.Random, year: int | None) -> date:
    """A day in ``year`` when one is asked for, else in the span of the whole set."""
    if year is None:
        return ISSUE_FIRST + timedelta(days=rng.randrange(ISSUE_SPAN_DAYS))
    return date(year, 1, 1) + timedelta(days=rng.randrange(ISSUE_SPAN_DAYS))


def invoice_number(rng: random.Random, digits: int = 0) -> str:
    """An invoice number of ``digits`` significant digits (1 to 6, drawn when 0), padded to eight.

    The first digit is never zero, so the padding zeros are really written when the layout
    keeps them.
    """
    width = digits or rng.randint(1, MAX_DIGITS)
    value = rng.randrange(10 ** (width - 1), 10**width)
    return f"{value:0{PADDED_WIDTH}d}"


def _buyer(rng: random.Random, personal: bool) -> Party:
    if personal:
        return Party(name=rng.choice(PERSON_NAMES), tax_code=None, address=rng.choice(ADDRESSES))
    return Party(
        name=rng.choice(BUYER_NAMES),
        tax_code=failing_tax_code(rng),
        address=rng.choice(ADDRESSES),
    )


def _quantity_price(rng: random.Random, currency: str) -> tuple[Decimal, Decimal]:
    if currency == "VND":
        return Decimal(rng.randint(1, 20)), Decimal(rng.randrange(10_000, 400_000, 1_000))
    return Decimal(rng.randint(1, 99_999)).scaleb(-3), Decimal(rng.randint(100, 99_999)).scaleb(-2)


def _lines(rng: random.Random, spec: Spec) -> list[InvoiceLine]:
    lines: list[InvoiceLine] = []
    for number in range(1, spec.rows + 1):
        qty, price = _quantity_price(rng, spec.currency)
        rate = spec.rates[(number - 1) % len(spec.rates)]
        item = rng.choice(ITEMS)
        lines.append(line(number, item, qty=qty, price=price, rate=rate, currency=spec.currency))
    if spec.discount:
        base = lines[0].amount or Decimal(0)
        amount = quantize_amount(base * DISCOUNT_SHARE, spec.currency)
        lines.append(discount_line(spec.rows + 1, amount, spec.rates[0]))
    return lines


def _head(rng: random.Random, issue: date, spec: Spec) -> Head:
    currency = spec.currency
    return Head(
        form="1",
        serial=random_serial(rng, issue),
        number=invoice_number(rng, spec.number_digits),
        issue_date=issue,
        signing_date=None,
        currency=currency,
        exchange_rate=None if currency == "VND" else EXCHANGE_RATE,
        tax_authority_code=authority_code(rng),
        signature_present=True,
    )


def draw_invoice(rng: random.Random, spec: Spec = Spec()) -> EInvoice:
    """Draw one good invoice: values, lines and totals from ``einvoice_build``."""
    if not MIN_ROWS <= spec.rows <= MAX_ROWS:
        raise ValueError("an item table has 1 to 12 rows")
    if not spec.rates:
        raise ValueError("an invoice needs at least one VAT rate")
    issue = _issue_day(rng, spec.year)
    head = _head(rng, issue, spec)
    seller = Party(
        name=rng.choice(SELLER_NAMES),
        tax_code=failing_tax_code(rng, spec.branch),
        address=rng.choice(ADDRESSES),
    )
    buyer = _buyer(rng, spec.personal_buyer)
    return assemble(seller, buyer, _lines(rng, spec), head)


def drawn[T](value: T | None, what: str) -> T:
    """The value of a drawn invoice: ``assemble`` always sets it; a missing one is an error."""
    if value is None:
        raise ValueError(f"a drawn invoice has no {what}")
    return value


def without_zeros(number: str) -> str:
    """An invoice number as written without its leading zeros."""
    return str(int(number))


def spaced_code(code: str) -> str:
    """The first ten digits of a tax code, each followed by a space; the branch part is kept."""
    return " ".join(code[:10]) + code[10:]
