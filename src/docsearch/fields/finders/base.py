"""Shared types of the value finders (M15-T05): a find, its doubts, lines with offsets.

A finder returns ``Found`` values. ``raw`` is always ``page.text[span.start:span.end]``, the
passage as written. Matching is done on the folded text (same length as the original), and the
value is read from the original. A find with any doubt is never ``sure``. OCR letters are read as
digits only by ``repair_digits``, which sets ``DIGIT_REPAIRED``. Pure, no I/O. Never log text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain.document_fields import FieldValue, TextSpan
from docsearch.fields.base import PageText

# Doubt codes. Each one says why a find may be wrong; a find with any doubt is never sure.
AMBIGUOUS_DATE: Final = "ambiguous_date"  # both readings of a slashed date are valid; English page
AMBIGUOUS_SEPARATOR: Final = "ambiguous_separator"  # one separator, 3 digits after, not VND
DIGIT_REPAIRED: Final = "digit_repaired"  # an OCR letter (O, l, I, |, S, B) was read as a digit
SPACING_REPAIRED: Final = "spacing_repaired"  # a space inside a digit group was removed
CHECK_DIGIT_FAILED: Final = "check_digit_failed"  # tax code check digit is wrong
PERSONAL_ID: Final = "personal_id"  # 12-digit personal ID: no public check digit
NO_CURRENCY: Final = "no_currency"  # an amount after a label, with no currency word
LAYOUT_NAME: Final = "layout_name"  # a party name found by its label run, not a role line
NO_ROLE: Final = "no_role"  # a party with no role heading, no "gọi là" line near its name
NAME_CUT: Final = "name_cut"  # a party name may go on, or a field or a representative may follow it
ROLE_JOINED: Final = "role_joined"  # a role heading written as one word ("Bênbán:"), read as a role
ROLE_UNCLEAR: Final = "role_unclear"  # a role heading with words that are no role and no letter

_LINE_RE: Final = re.compile(r"[^\r\n]+")
_DIGITS: Final = "0123456789"
_SEPARATORS: Final = frozenset(" .,/-\u2013")
# OCR letters that stand for a digit, read as the digit they most likely are.
_CONFUSED: Final = {"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", "S": "5", "B": "8"}


@dataclass(frozen=True, slots=True)
class Found:
    """One value found in a page.

    Attributes:
        value: The typed value (text, a date or a Decimal).
        raw: The passage as written: ``page.text[span.start:span.end]``.
        page: 1-based page number.
        span: Offsets of ``raw`` in the NFC page text.
        doubts: Lower snake case codes saying why the value may be wrong; empty when none.
    """

    value: FieldValue
    raw: str
    page: int
    span: TextSpan
    doubts: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.raw.strip():
            raise ValueError("raw passage must not be blank")
        if self.span.end - self.span.start != len(self.raw):
            raise ValueError("raw must be the text at span")


@dataclass(frozen=True, slots=True, kw_only=True)
class AmountFound(Found):
    """A found amount with its currency code (``VND``, ``USD``, ``EUR``, or ``""`` for none)."""

    currency: str


@dataclass(frozen=True, slots=True)
class Line:
    """A line of the page text with its offset in that text. Blank lines are not kept.

    Attributes:
        start: Offset of the first character of the line in the page text.
        text: The line as written, without its line break.
    """

    start: int
    text: str

    @property
    def end(self) -> int:
        """Offset just after the last character of the line."""
        return self.start + len(self.text)


def page_lines_at(page: PageText) -> tuple[Line, ...]:
    """The non-blank lines of the page with their offsets, in order."""
    return tuple(
        Line(match.start(), match.group())
        for match in _LINE_RE.finditer(page.text)
        if match.group().strip()
    )


def strip_span(text: str, start: int, end: int) -> tuple[int, int]:
    """``(start, end)`` moved inward past white space at both ends of ``text[start:end]``."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def make_found(
    value: FieldValue, page: PageText, start: int, end: int, doubts: Sequence[str] = ()
) -> Found:
    """A find for ``page.text[start:end]``; the raw passage is read from the page."""
    return Found(
        value=value,
        raw=page.text[start:end],
        page=page.number,
        span=TextSpan(start, end),
        doubts=tuple(doubts),
    )


def repair_digits(parts: Sequence[str]) -> tuple[tuple[str, ...], bool] | None:
    """Read OCR letters as digits in the digit groups ``parts`` of one value.

    Only digits, separators and at most one OCR confusion in all the parts are allowed. Returns
    the repaired parts and whether a letter was replaced, or None when any other letter is in a
    part or there are two or more confusions. The raw parts are never changed by the caller.
    """
    confusions = 0
    repaired: list[str] = []
    for part in parts:
        chars: list[str] = []
        for ch in part:
            if ch in _CONFUSED:
                confusions += 1
                chars.append(_CONFUSED[ch])
            elif ch in _DIGITS or ch in _SEPARATORS:
                chars.append(ch)
            else:
                return None
        repaired.append("".join(chars))
    if confusions > 1:
        return None
    return tuple(repaired), confusions == 1
