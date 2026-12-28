"""Period fields of a contract (M15-T08): start date, end date and duration, as written.

A start date stands after "từ ngày" (or "có hiệu lực từ ngày"), an end date after "đến ngày",
"kết thúc ngày" or "đến hết ngày", on a line that names a term or a validity. A line about a
payment or a delivery is never a period. A duration is a line that begins "Thời hạn:" or "Thời gian
thực hiện hợp đồng:" (after an article number such as "Điều 7." when there is one) and holds only
"12 tháng" (optionally "kể từ ngày ký") as written; a term inside a sentence is read too, but stays
``check``. No end date is computed. A line about an authorisation gives no period, and on a scan
a term unit with one wrong letter is repaired and kept ``check`` (M15-T40). Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.domain.document_fields import ReadField, RecordSource
from docsearch.domain.document_lists import DURATION, END_DATE, START_DATE
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import ContractContext, folded_before, has_word, line_at
from docsearch.fields.contracts.labels import (
    NOT_PERIOD_WORDS,
    PERIOD_END_WORDS,
    PERIOD_LINE_WORDS,
    PERIOD_START_WORDS,
)
from docsearch.fields.contracts.scan_repair import OCR_LETTER
from docsearch.fields.finders import Found
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold, same_word
from docsearch.text.normalize import to_nfc

_START_RE: Final = re.compile(
    r"(?<!\w)(?:"
    + "|".join(fold(word).replace(" ", r"\s+") for word in PERIOD_START_WORDS)
    + r")\s*$"
)
_END_RE: Final = re.compile(
    r"(?<!\w)(?:"
    + "|".join(fold(word).replace(" ", r"\s+") for word in PERIOD_END_WORDS)
    + r")\s*$"
)
# Folded text (see ``fields.matching.fold``): accents are gone.
# "Thời hạn:", "Thời hạn hợp đồng:", "Thời hạn bảo hiểm:" (not a payment term), "Thời gian ...:",
# "Thời gian thực hiện hợp đồng:", and "Điều 7. " or "Điều 7: " before any of them (M15-T39).
_DURATION_LABEL_RE: Final = re.compile(
    r"(?:dieu\s+\d{1,3}\s*[.:]\s*)?"
    r"(?:thoi han(?:\s+(?!thanh toan)[a-z]+){0,2}|thoi gian thuc hien(?:\s+hop dong)?)\s*:"
)
_DURATION_VALUE_RE: Final = re.compile(
    r"\d{1,3}\s+(?:thang|nam|ngay)(?:\s+ke tu ngay\s+(?:ky|co hieu luc))?"
)
# A term in a sentence: "Hợp đồng có hiệu lực trong 12 tháng", "Thời hạn hợp đồng là 02 năm",
# "The term of this agreement is 12 months".
_TERM_RE: Final = re.compile(
    r"(?:(?<!het )hieu luc trong(?: vong| thoi han)?|thoi han(?: thuc hien| thue)?"
    r"(?: cua)?(?: hop dong)?(?: nay)?\s*(?:la|:)|the term of this agreement is)\s*"
    r"(\d{1,3}\s*(?:\([^()]{1,30}\)\s*)?(?:ngay|thang|nam|months?|years?|days?))(?!\w)"
)
_WS_RE: Final = re.compile(r"\s+")
_MAX_TERM_DIGITS: Final = 3
# The unit of a term with one wrong letter on a scan ("ngờy" for "ngày"); folded word, the unit.
_UNITS: Final[tuple[tuple[str, str], ...]] = (("thang", "tháng"), ("nam", "năm"), ("ngay", "ngày"))
_SENTENCE_END_RE: Final = re.compile(r"([.;])(?=\s|$)")


def _period_line(folded: str) -> bool:
    return has_word(folded, PERIOD_LINE_WORDS) and not has_word(folded, NOT_PERIOD_WORDS)


def _dates(ctx: ContractContext, pattern: re.Pattern[str]) -> list[Found]:
    """The dates of the contract preceded by ``pattern`` on a period line, in order."""
    found: list[Found] = []
    for pf in ctx.pages:
        for date in pf.dates:
            line = line_at(pf.lines, date.span.start)
            if line is None or not _period_line(fold(line.text)):
                continue
            if pattern.search(folded_before(pf.page, line, date.span.start)):
                found.append(date)
    return found


def _read_date(ctx: ContractContext, name: str, candidates: Sequence[Found]) -> ReadField | None:
    if not candidates:
        return None
    main, others = candidates[0], list(candidates[1:])
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=others)
    return to_field(name, main, level, reasons)


def _sentence_end(text: str, begin: int, stop: int) -> int:
    """The end of the first sentence of ``text[begin:stop]``: a full stop or ";" then white space.

    A labelled line holds the term and then a sentence of another matter, which is not the term.
    """
    match = _SENTENCE_END_RE.search(text, begin, stop)
    return stop if match is None else match.start(1)


def _repaired_unit(raw: str) -> str | None:
    """The term "365 ngày" read from the scan's "365 ngờy": a number and a unit one letter off."""
    words = raw.split()
    if len(words) != 2 or not words[0].isdigit() or len(words[0]) > _MAX_TERM_DIGITS:
        return None
    for folded_unit, unit in _UNITS:
        if same_word(folded_unit, fold(words[1])):
            return f"{words[0]} {unit}"
    return None


def _duration_at(source: RecordSource, page: PageText, begin: int, stop: int) -> Found | None:
    """The term at ``page.text[begin:stop]``: as written, or on a scan with its unit repaired."""
    if begin >= stop:
        return None
    if _DURATION_VALUE_RE.fullmatch(fold(page.text[begin:stop])) is not None:
        return make_found(_WS_RE.sub(" ", to_nfc(page.text[begin:stop])), page, begin, stop)
    repaired = _repaired_unit(page.text[begin:stop]) if source is RecordSource.SCAN else None
    if repaired is None:
        return None
    return make_found(repaired, page, begin, stop, (OCR_LETTER,))


def _duration_found(ctx: ContractContext) -> Found | None:
    """The first "Thời hạn: 12 tháng ..." line whose value is only the term, as written."""
    for pf in ctx.pages:
        for line in pf.lines:
            lead = len(line.text) - len(line.text.lstrip())
            folded = fold(line.text.strip())
            match = _DURATION_LABEL_RE.match(folded)
            if match is None:
                continue
            begin, stop = strip_span(pf.page.text, line.start + lead + match.end(), line.end)
            stop = _sentence_end(pf.page.text, begin, stop)
            while stop > begin and pf.page.text[stop - 1] == ".":
                stop -= 1
            begin, stop = strip_span(pf.page.text, begin, stop)
            found = _duration_at(ctx.source, pf.page, begin, stop)
            if found is not None:
                return found
    return None


def _term_found(ctx: ContractContext) -> Found | None:
    """The first term written inside a sentence, such as "có hiệu lực trong 12 tháng"."""
    for pf in ctx.pages:
        match = _TERM_RE.search(fold(pf.page.text))
        if match is not None:
            begin, stop = match.span(1)
            text = _WS_RE.sub(" ", to_nfc(pf.page.text[begin:stop]))
            return make_found(text, pf.page, begin, stop)
    return None


def read_period(ctx: ContractContext) -> list[ReadField]:
    """Start date, end date and the written duration of the contract."""
    fields: list[ReadField] = []
    start = _read_date(ctx, START_DATE, _dates(ctx, _START_RE))
    end = _read_date(ctx, END_DATE, _dates(ctx, _END_RE))
    labelled = _duration_found(ctx)
    duration = labelled or _term_found(ctx)
    if start is not None:
        fields.append(start)
    if end is not None:
        fields.append(end)
    if duration is not None:
        level, reasons = judge(duration, source=ctx.source, labelled=labelled is not None)
        fields.append(to_field(DURATION, duration, level, reasons))
    return fields
