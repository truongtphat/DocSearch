"""The written duration of a contract (M15-T08, M15-T47): a labelled term, as written.

A label is "Thời hạn ...:", "Thời gian thực hiện / thử việc / thi công ...:", "Kỳ hạn ...:" or
"Hợp đồng có hiệu lực ...:", with the words of ``labels.DURATION_TERM_WORDS`` only (a warranty or a
delivery period is no term). The value after it is the term as written, to the end of its
sentence: "12 tháng", "mười hai (12) tháng kể từ ngày ký", "12 (mười hai) tháng", "90 ngày kể từ
ngày bàn giao mặt bằng", "cho đến khi hai bên hoàn thành nghĩa vụ". When the words and the digits
of a term disagree, or the words are not read, the doubt ``words_digits`` keeps it to check. On a
scan a unit with one wrong letter is repaired and kept to check (M15-T40). Pure, no I/O.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import PageText
from docsearch.fields.certainty import NO_LABEL
from docsearch.fields.contracts.context import (
    ContractContext,
    PageFinds,
    names_term_not_in_subject,
)
from docsearch.fields.contracts.labels import DURATION_TERM_WORDS
from docsearch.fields.contracts.scan_repair import OCR_LETTER
from docsearch.fields.finders import Found
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold, same_word
from docsearch.text.languages.vi.number_words import parse_vietnamese_number
from docsearch.text.normalize import to_nfc

WORDS_DIGITS: Final = "words_digits"  # the words and the digits of a term disagree, or are unread
SEVERAL_TERMS: Final = "several_terms"  # two labelled terms of the contract differ
_MAX_TERM_DIGITS: Final = 3
_WS_RE: Final = re.compile(r"\s+")
_SENTENCE_END_RE: Final = re.compile(r"([.;])(?=\s|$)")
# The unit of a term with one wrong letter on a scan ("ngờy" for "ngày"); folded word, the unit.
_UNITS: Final[tuple[tuple[str, str], ...]] = (("thang", "tháng"), ("nam", "năm"), ("ngay", "ngày"))
# Folded. The terms of the label, longest first; a space in a term is any white space, or none
# (a scan joins "hiệu lực" into "hiệulực").
TERM_PATTERN: Final = "|".join(
    sorted((fold(word).replace(" ", r"\s*") for word in DURATION_TERM_WORDS), key=len, reverse=True)
)
# "Thời hạn:", "Thời hạn hợp đồng:", "Thời hạn hiệu lực hợp đồng:", "Thời gian thực hiện hợp đồng:",
# "Kỳ hạn vay:", "Hợp đồng có hiệu lực:", and "Điều 7. " or "Điều 7: " before any of them.
_DURATION_LABEL_RE: Final = re.compile(
    r"(?:dieu\s+\d{1,3}\s*[.:]\s*)?"
    rf"(?:thoi han(?:\s+(?:{TERM_PATTERN})){{0,3}}"
    rf"|thoi gian(?:\s+(?:{TERM_PATTERN})){{1,3}}"
    r"|ky han(?:\s+(?:vay|hop dong|thue))?"
    r"|hop dong co hieu luc)\s*:"
)
_TAIL: Final = r"(?:\s+ke tu ngay\s+[a-z]+(?:\s+[a-z]+){0,5})?"
_UNIT: Final = r"(?P<unit>thang|nam|ngay)"
_WORDS: Final = r"[a-z]+(?:\s+[a-z]+){0,4}"
# "12 tháng", "12 tháng kể từ ngày ký", "ba (03) năm", "mười hai (12) tháng", "12 (mười hai) tháng".
_DIGITS_RE: Final = re.compile(rf"(?P<digits>\d{{1,3}})\s+{_UNIT}{_TAIL}")
_WORDS_DIGITS_RE: Final = re.compile(
    rf"(?P<words>{_WORDS})?\s*\(\s*(?P<digits>\d{{1,3}})\s*\)\s*{_UNIT}{_TAIL}"
)
_DIGITS_WORDS_RE: Final = re.compile(
    rf"(?P<digits>\d{{1,3}})\s*\(\s*(?P<words>{_WORDS})\s*\)\s*{_UNIT}{_TAIL}"
)
_CLAUSE_RE: Final = re.compile(r"(?:cho\s+)?den khi [a-z]+(?:\s+[a-z]+){0,20}")


def _repaired_unit(raw: str) -> str | None:
    """The term "365 ngày" read from the scan's "365 ngờy": a number and a unit one letter off."""
    words = raw.split()
    if len(words) != 2 or not words[0].isdigit() or len(words[0]) > _MAX_TERM_DIGITS:
        return None
    for folded_unit, unit in _UNITS:
        if same_word(folded_unit, fold(words[1])):
            return f"{words[0]} {unit}"
    return None


def _words_doubts(folded: str) -> tuple[str, ...]:
    """The doubt of a term whose words and digits do not agree (or whose words are not read)."""
    match = _WORDS_DIGITS_RE.fullmatch(folded) or _DIGITS_WORDS_RE.fullmatch(folded)
    if match is None or match.group("words") is None:
        return ()
    words = parse_vietnamese_number(match.group("words"))
    return () if words == int(match.group("digits")) else (WORDS_DIGITS,)


def _as_written(page: PageText, begin: int, stop: int, doubts: tuple[str, ...] = ()) -> Found:
    return make_found(_WS_RE.sub(" ", to_nfc(page.text[begin:stop])), page, begin, stop, doubts)


def _duration_at(source: RecordSource, page: PageText, begin: int, stop: int) -> Found | None:
    """The term at ``page.text[begin:stop]``: as written, or on a scan with its unit repaired."""
    if begin >= stop:
        return None
    folded = fold(page.text[begin:stop])
    if _DIGITS_RE.fullmatch(folded) is not None or _CLAUSE_RE.fullmatch(folded) is not None:
        return _as_written(page, begin, stop)
    if _WORDS_DIGITS_RE.fullmatch(folded) or _DIGITS_WORDS_RE.fullmatch(folded):
        return _as_written(page, begin, stop, _words_doubts(folded))
    repaired = _repaired_unit(page.text[begin:stop]) if source is RecordSource.SCAN else None
    if repaired is None:
        return None
    return make_found(repaired, page, begin, stop, (OCR_LETTER,))


def _sentence_end(text: str, begin: int, stop: int) -> int | None:
    """The offset of the first full stop or ";" of ``text[begin:stop]`` that ends a sentence (white
    space or the end follows), or None."""
    match = _SENTENCE_END_RE.search(text, begin, stop)
    return None if match is None else match.start(1)


def _value_stop(pf: PageFinds, index: int, begin: int) -> int | None:
    """Where the value of the label on line ``index`` ends: at its sentence end, on this line or
    on the next (a wrapped clause). A clause that never ends is None; a term with no full stop
    ends with its line."""
    line = pf.lines[index]
    begin, _stop = strip_span(pf.page.text, begin, line.end)
    end = _sentence_end(pf.page.text, begin, line.end)
    if end is not None or _CLAUSE_RE.match(fold(pf.page.text[begin : line.end])) is None:
        return line.end if end is None else end
    if index + 1 < len(pf.lines):
        return _sentence_end(pf.page.text, begin, pf.lines[index + 1].end)
    return None


def _label_value(pf: PageFinds, index: int, begin: int) -> tuple[int, int] | None:
    """The value of the label on line ``index`` from ``begin``, white space and the full stop
    removed; None when the value does not end."""
    stop = _value_stop(pf, index, begin)
    if stop is None:
        return None
    begin, stop = strip_span(pf.page.text, begin, stop)
    while stop > begin and pf.page.text[stop - 1] == ".":
        stop -= 1
    return strip_span(pf.page.text, begin, stop)


def _labelled_terms(ctx: ContractContext) -> list[Found]:
    """Every labelled line whose value is a term, in reading order."""
    terms: list[Found] = []
    for pf in ctx.pages:
        for index, line in enumerate(pf.lines):
            lead = len(line.text) - len(line.text.lstrip())
            folded = fold(line.text.strip())
            match = _DURATION_LABEL_RE.match(folded)
            if match is None:
                continue
            span = _label_value(pf, index, line.start + lead + match.end())
            if span is None:
                continue
            found = _duration_at(ctx.source, pf.page, *span)
            if found is not None:
                terms.append(_term_checked(found, match.group(0), ctx))
    return terms


def _term_checked(found: Found, label: str, ctx: ContractContext) -> Found:
    """The term, to check when its label names an object, an appendix or a probation that the
    subject does not name."""
    if not names_term_not_in_subject(label, ctx):
        return found
    return replace(found, doubts=(*found.doubts, NO_LABEL))


def duration_found(ctx: ContractContext) -> Found | None:
    """The first labelled term, as written; a doubt when another labelled term says otherwise.

    None when there is no labelled term. Two labelled terms that differ are both kept in view,
    so the first one goes to check (``several_terms``).
    """
    terms = _labelled_terms(ctx)
    if not terms:
        return None
    first = terms[0]
    if any(fold(str(term.value)) != fold(str(first.value)) for term in terms[1:]):
        return replace(first, doubts=(*first.doubts, SEVERAL_TERMS))
    return first
