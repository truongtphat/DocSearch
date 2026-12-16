"""Rule ``words``: the amount in words must read as the total.

VND: the whole number ("... đồng chẵn"). Other currencies: the whole units before "đô la Mỹ"
and, when cents words follow, the cents before "xu" (the synthetic format of M13-T02). Missing
words raise no flag; words that do not read as the amount raise one.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.amounts import minor_units
from docsearch.invoices.checks.base import CheckContext, flag
from docsearch.text.languages.vi.number_words import fold_text, parse_vietnamese_number

_FOREIGN_TAIL_RE: Final = re.compile(r"\bdo la(?: my)?\b")
_CENTS_RE: Final = re.compile(r"(?P<cents>.*?)\s*\b(?:xu|cents?)")
_CENTS_PER_UNIT: Final = 100


def read_amount_words(text: str, currency: str) -> tuple[int, int | None] | None:
    """(whole units, cents or None) read from the words; None when they do not read as an amount.

    Cents are None when the words carry no cents part.
    """
    if currency == "VND":
        whole = parse_vietnamese_number(text)
        return None if whole is None else (whole, None)
    return _read_foreign(text)


def _read_foreign(text: str) -> tuple[int, int | None] | None:
    folded = fold_text(text)
    match = _FOREIGN_TAIL_RE.search(folded)
    head = folded if match is None else folded[: match.start()]
    tail = "" if match is None else folded[match.end() :].strip()
    whole = parse_vietnamese_number(head)
    if whole is None:
        return None
    if not tail:
        return whole, None
    cents_match = _CENTS_RE.fullmatch(tail)
    if cents_match is None:
        return None
    cents = parse_vietnamese_number(cents_match.group("cents"))
    if cents is None or cents >= _CENTS_PER_UNIT:
        return None
    return whole, cents


def _agrees(parts: tuple[int, int | None], expected: int, currency: str) -> bool:
    """``expected`` is in the smallest unit. Whole units must agree; cents only when written."""
    whole, cents = parts
    if currency == "VND":
        return whole == expected
    expected_whole, expected_cents = divmod(expected, _CENTS_PER_UNIT)
    return whole == expected_whole and (cents is None or cents == expected_cents)


def _found_minor(parts: tuple[int, int | None], currency: str) -> int:
    whole, cents = parts
    return whole if currency == "VND" else whole * _CENTS_PER_UNIT + (cents or 0)


class WordsCheck:
    """The amount in words against the total."""

    code = "words"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        if invoice.total_in_words is None:
            return
        currency = invoice.currency
        expected = minor_units(invoice.total, currency)
        parts = read_amount_words(invoice.total_in_words, currency)
        if parts is not None and _agrees(parts, expected, currency):
            return
        found = "none" if parts is None else str(_found_minor(parts, currency))
        yield flag(self.code, ("expected", str(expected)), ("found", found))
