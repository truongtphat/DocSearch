"""Code finders (M15-T05): tax codes after "Mã số thuế", "MST" or "tax code", and document numbers.

A tax code is read through ``parse_tax_code``. A wrong check digit gives the doubt
``check_digit_failed``; a personal ID (12 digits) gives ``personal_id``. The value is the
canonical digits; ``raw`` is the code as written. A document number, such as "12/2026/HĐMB-ABC",
is kept as written: it ends at two spaces, a comma, "ngày" or the line end, and must hold a digit.
OCR letters are read as digits only through ``repair_digits``. A complete code on the label's line
is never joined with the next line (M15-T25). Known limit: a branch code cut exactly after its
tenth digit ("5555555555" / "001") is read as the ten-digit code, the same as a code above an
address. Pure, no I/O. Never log text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import (
    CHECK_DIGIT_FAILED,
    DIGIT_REPAIRED,
    PERSONAL_ID,
    SPACING_REPAIRED,
    Found,
    make_found,
    repair_digits,
    strip_span,
)
from docsearch.fields.finders.labels import after_label
from docsearch.fields.matching import fold
from docsearch.text.tax_code import TaxCodeForm, parse_tax_code

TAX_LABELS: Final[tuple[str, ...]] = (
    "mã số thuế",
    "mã số doanh nghiệp",
    "mã số DN",
    "MST",
    "tax code",
    "tax id",
)
_CANDIDATE_RE: Final = re.compile(r"[0-9oil|sb](?:[0-9oil|sb .\-\u2013]*[0-9oil|sb])?")
# Characters a tax code may end or start with: digits and the OCR letters that stand for them.
_EDGE_CHARS: Final = frozenset("0123456789OoIl|SB")
# A code starts within this many characters of its label; the window leaves room for its end.
_CODE_START_LIMIT: Final = 60
_CODE_WINDOW: Final = 120
_NUMBER_END_RE: Final = re.compile(r"  |\t|,|(?<!\w)ngay(?!\w)")


def _trimmed(text: str, start: int, end: int) -> tuple[int, int]:
    """``(start, end)`` moved inward past any character that cannot be part of a code."""
    while start < end and text[start] not in _EDGE_CHARS:
        start += 1
    while end > start and text[end - 1] not in _EDGE_CHARS:
        end -= 1
    return start, end


def _with_next_line(text: str, start: int, end: int) -> int:
    """``end``, or the end of the next line when the code is cut at the line end.

    The value of a label may wrap: "Mã số thuế: 4713" and "894 943." on the next line.
    """
    line_break = text.find("\n", end)
    if line_break < 0 or not re.search(r"\d\s*$", text[start:end]):
        return end
    following = text.find("\n", line_break + 1)
    stop = len(text) if following < 0 else following
    return stop if re.match(r"\s*\d", text[line_break + 1 : stop]) else end


def _first_code(page: PageText, start: int, end: int) -> Found | None:
    """The first tax code of a valid form in ``page.text[start:end]``, or None."""
    text = page.text[start:end].replace("\n", " ")
    for match in _CANDIDATE_RE.finditer(fold(text)):
        if match.start() > _CODE_START_LIMIT:
            return None
        begin, stop = _trimmed(page.text, start + match.start(), start + match.end())
        found = _read_code(page, begin, stop)
        if found is not None:
            return found
    return None


def _tax_code_at(page: PageText, start: int, end: int) -> Found | None:
    """A complete code on the label's line; only if there is none, one joined with the next line."""
    limit = start + _CODE_WINDOW
    line_end = min(end, limit)
    found = _first_code(page, start, line_end)
    if found is not None:
        return found
    joined_end = min(_with_next_line(page.text, start, line_end), limit)
    if joined_end == line_end:
        return None
    return _first_code(page, start, joined_end)


def _read_code(page: PageText, start: int, end: int) -> Found | None:
    if start >= end:
        return None
    raw = page.text[start:end]
    repaired = repair_digits((raw.replace("\n", " "),))
    if repaired is None:
        return None
    (text,), changed = repaired
    tax = parse_tax_code(text)
    if tax is None:
        return None
    doubts = [DIGIT_REPAIRED] if changed else []
    if "\n" in raw:
        doubts.append(SPACING_REPAIRED)
    if tax.check_ok is False:
        doubts.append(CHECK_DIGIT_FAILED)
    if tax.form is TaxCodeForm.PERSONAL:
        doubts.append(PERSONAL_ID)
    return make_found(tax.digits, page, start, end, doubts)


def find_tax_codes(page: PageText) -> tuple[Found, ...]:
    """Tax codes written after a tax-code label, in page order."""
    found: list[Found] = []
    for hit in after_label(page, TAX_LABELS):
        item = _tax_code_at(page, hit.span.start, hit.span.end)
        if item is not None and not any(_overlaps(item, other) for other in found):
            found.append(item)
    return tuple(found)


def _overlaps(first: Found, second: Found) -> bool:
    """True when two finds cover the same characters, e.g. "Mã số thuế" and "MST" on one line."""
    return first.span.start < second.span.end and second.span.start < first.span.end


def _document_number(page: PageText, start: int, end: int) -> Found | None:
    """The passage at ``[start, end)`` cut where a document number ends, if it holds a digit."""
    cut = _NUMBER_END_RE.search(fold(page.text[start:end]))
    stop = start + cut.start() if cut is not None else end
    begin, stop = strip_span(page.text, start, stop)
    raw = page.text[begin:stop]
    if begin >= stop or not any(ch.isdigit() for ch in raw):
        return None
    return make_found(raw, page, begin, stop)


def find_numbers(page: PageText, labels: Sequence[str]) -> tuple[Found, ...]:
    """Document numbers written after one of ``labels``, kept as written, in page order."""
    found: list[Found] = []
    for hit in after_label(page, labels):
        item = _document_number(page, hit.span.start, hit.span.end)
        if item is not None:
            found.append(item)
    return tuple(found)
