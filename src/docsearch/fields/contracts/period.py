"""Period fields of a contract (M15-T08, M15-T47): start date, end date and duration, as written.

A start date stands after "từ ngày", "từ" or "có hiệu lực từ ngày", "Ngày bắt đầu:", an end date
after "đến ngày", "đến", "kết thúc ngày", "đến hết ngày" or "Ngày kết thúc:", on a line that names a
term or a validity. A date is sure only after a known label of this contract ("Thời hạn ...:",
"Thời gian <term words>:", "Kỳ hạn ...:", "Hợp đồng (này) có hiệu lực", "Ngày bắt đầu/kết thúc
<term>:", or the English forms); only the words of a date may stand between the label and the date.
Any other words make it a date to check (``no_label``). A term with an object or a service
("bảo hiểm", "vận chuyển") is sure only when the contract's subject names the same thing. A line
about a payment, a delivery, a law, a licence or an authorisation is never a period. The word
"ngày" that opens a written date belongs to the date. An end before its start is to check. A
duration is a labelled term (see ``duration.py``), or a term written inside a sentence ("có hiệu
lực trong 12 tháng"), which stays ``check``. No end date is computed. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from typing import Final

from docsearch.domain.document_fields import ReadField
from docsearch.domain.document_lists import DURATION, END_DATE, START_DATE
from docsearch.fields.certainty import NO_LABEL, judge, to_field
from docsearch.fields.contracts.context import (
    ContractContext,
    PageFinds,
    folded_before,
    has_word,
    line_at,
    names_appendix_not_in_subject,
    names_term_not_in_subject,
)
from docsearch.fields.contracts.duration import TERM_PATTERN, duration_found
from docsearch.fields.contracts.labels import (
    NOT_PERIOD_WORDS,
    PERIOD_END_WORDS,
    PERIOD_LINE_WORDS,
    PERIOD_START_WORDS,
)
from docsearch.fields.finders import Found, Line
from docsearch.fields.finders.base import make_found
from docsearch.fields.matching import fold
from docsearch.text.normalize import to_nfc

# "Ngày bắt đầu vận chuyển:", "Ngày kết thúc thực hiện:": the words of a term, then the colon.
_START_LABEL: Final = rf"ngay bat dau(?:\s+(?:{TERM_PATTERN})){{0,2}}\s*:"
_END_LABEL: Final = rf"ngay ket thuc(?:\s+(?:{TERM_PATTERN})){{0,2}}\s*:"
_START_RE: Final = re.compile(
    r"(?<!\w)(?:"
    + "|".join([*(fold(word).replace(" ", r"\s+") for word in PERIOD_START_WORDS), _START_LABEL])
    + r")\s*$"
)
_END_RE: Final = re.compile(
    r"(?<!\w)(?:"
    + "|".join([*(fold(word).replace(" ", r"\s+") for word in PERIOD_END_WORDS), _END_LABEL])
    + r")\s*$"
)
# The words that open a written date: the date's own "ngày" is part of the date (see ``_dates``).
_WORD_DATE_OPENER: Final = "ngay "
# A term in a sentence: "Hợp đồng có hiệu lực trong 12 tháng", "Thời hạn hợp đồng là 02 năm",
# "The term of this agreement is 12 months".
_TERM_RE: Final = re.compile(
    r"(?:(?<!het )hieu luc trong(?: vong| thoi han)?|thoi han(?: thuc hien| thue)?"
    r"(?: cua)?(?: hop dong)?(?: nay)?\s*(?:la|:)|the term of this agreement is)\s*"
    r"(\d{1,3}\s*(?:\([^()]{1,30}\)\s*)?(?:ngay|thang|nam|months?|years?|days?))(?!\w)"
)
# A date is a period only after a known term of this contract: "Thời hạn ...:", "Thời gian <term
# words>:", "Kỳ hạn ...:", "Hợp đồng (này) có hiệu lực", "Ngày bắt đầu/kết thúc <term>:", or the
# English forms. Only the words of a date may follow (from, to, từ, đến, kể từ, hết, ngày, dates).
_CONNECTOR: Final = (
    r"(?:(?<!\w)(?:tu|ke|from|den|to|het|ngay|ket\s+thuc"
    r"|\d{1,2}\s+thang\s+\d{1,2}\s+nam\s+\d{4}|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}"
    r"|\d{1,2}\s+(?:january|february|march|april|may|june|july|august|september|october"
    r"|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+\d{4})(?!\w)\s*)"
)
_LABEL_KIND: Final = "|".join(
    [
        rf"thoi han(?:\s+(?:{TERM_PATTERN})){{0,3}}",
        rf"ky han(?:\s+(?:{TERM_PATTERN})){{0,3}}",
        rf"(?:period\s*/\s*)?thoi gian(?:\s+(?:{TERM_PATTERN})){{0,3}}",
        r"(?:(?:hop dong(?: khung)?|phu luc)(?:\s+nay)?\s+)?(?:co\s+)?hieu\s*luc"
        r"(?:\s+(?:hop dong(?: khung)?|phu luc))?",
        rf"ngay (?:bat dau|ket thuc)(?:\s+(?:{TERM_PATTERN})){{0,2}}",
        r"(?:the\s+)?(?:term|effective period|validity)"
        r"(?:\s+of\s+(?:the|this)\s+(?:agreement|contract))?",
        r"(?:the\s+)?term\s+of\s+(?:the|this)\s+(?:agreement|contract)\s+runs?",
        r"(?:(?:this|the)\s+)?(?:agreement|contract)\s+"
        r"(?:(?:is|shall be|shall)\s+)?(?:effective|valid|in force|runs?|takes effect)",
    ]
)
_KNOWN_LABEL_RE: Final = re.compile(
    r"(?:^|(?<=[.;:]))\s*(?:dieu\s+\d{1,3}\s*[.:]\s*)?"
    rf"(?:{_LABEL_KIND})\s*(?:la\s+|is\s+)?:?\s*(?:{_CONNECTOR})*$"
)
_WS_RE: Final = re.compile(r"\s+")


def _clause_before(pf: PageFinds, line: Line, date: Found) -> str:
    """The folded clause of a date: the line from its last full stop or ";" up to the date's end.
    A law, a licence or another paper named in another sentence of the same line is not this
    date's words."""
    text = pf.page.text[line.start : date.span.end]
    before = text[: date.span.start - line.start]
    cut = max(before.rfind("."), before.rfind(";"))
    return fold(text[cut + 1 :])


def _period_line(pf: PageFinds, line: Line, date: Found) -> bool:
    """True when the line names a term or a validity and the date's clause names no payment,
    licence, law or other paper."""
    if not has_word(fold(line.text), PERIOD_LINE_WORDS):
        return False
    return not has_word(_clause_before(pf, line, date), NOT_PERIOD_WORDS)


def _words_before(folded: str, date_raw: str) -> str:
    """The folded words before a date. A date written "ngày 05 tháng 3 năm 2026" carries its
    "ngày": the words before it are read with that word, so "từ ngày" matches it."""
    if fold(date_raw).startswith("ngay"):
        return folded + _WORD_DATE_OPENER
    return folded


def _known_label(words: str, ctx: ContractContext) -> bool:
    """True when the words before a date are a known label of a term, and name no object the
    subject does not name."""
    return (
        _KNOWN_LABEL_RE.search(words) is not None
        and not names_term_not_in_subject(words, ctx)
        and not names_appendix_not_in_subject(words, ctx)
    )


def _dates(ctx: ContractContext, pattern: re.Pattern[str]) -> list[Found]:
    """The dates of the contract preceded by ``pattern`` on a period line, in order. A date
    whose words are no known label of a term is kept, to check (``no_label``)."""
    found: list[Found] = []
    for pf in ctx.pages:
        for found_date in pf.dates:
            line = line_at(pf.lines, found_date.span.start)
            if line is None or not _period_line(pf, line, found_date):
                continue
            before = _words_before(
                folded_before(pf.page, line, found_date.span.start), found_date.raw
            )
            if pattern.search(before) is None:
                continue
            if _known_label(before, ctx):
                found.append(found_date)
            else:
                found.append(replace(found_date, doubts=(*found_date.doubts, NO_LABEL)))
    return found


def _read_date(
    ctx: ContractContext, name: str, candidates: Sequence[Found], *, agrees: bool | None = None
) -> ReadField | None:
    if not candidates:
        return None
    main, others = candidates[0], list(candidates[1:])
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=others, agrees=agrees)
    return to_field(name, main, level, reasons)


def _ends_before_start(start: ReadField | None, end: Found | None) -> bool | None:
    """False when the end date is before the start date, else None (nothing to compare)."""
    if start is None or end is None:
        return None
    if isinstance(start.value, date) and isinstance(end.value, date) and end.value < start.value:
        return False
    return None


def _duration_or_term(ctx: ContractContext) -> tuple[Found | None, bool]:
    """The labelled duration, else a term written in a sentence; and whether it is labelled."""
    labelled = duration_found(ctx)
    if labelled is not None:
        return labelled, True
    return _term_found(ctx), False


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
    starts = _dates(ctx, _START_RE)
    ends = _dates(ctx, _END_RE)
    start = _read_date(ctx, START_DATE, starts)
    end_doubt = _ends_before_start(start, ends[0] if ends else None)
    end = _read_date(ctx, END_DATE, ends, agrees=end_doubt)
    duration, labelled = _duration_or_term(ctx)
    if start is not None:
        fields.append(start)
    if end is not None:
        fields.append(end)
    if duration is not None:
        level, reasons = judge(duration, source=ctx.source, labelled=labelled)
        fields.append(to_field(DURATION, duration, level, reasons))
    return fields
