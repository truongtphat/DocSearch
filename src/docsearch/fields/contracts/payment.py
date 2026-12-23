"""Payment passage of a contract (M15-T08): the text under a payment heading or a payment label.

Under an article heading that names a payment ("Điều 3. Phương thức thanh toán") the passage runs
to the next article, labelled lines included. When the heading names a price too ("Giá hợp đồng và
phương thức thanh toán"), it starts at the first payment label below it. Without such a heading it
is the paragraph after a label ("Thanh toán:", "Phương thức thanh toán:").

It is kept as written, with its white space collapsed. It gets the doubt ``long_passage`` when it
is cut at 1,000 characters, and ``open_passage`` when its end is not certain: the page ends first,
or a paragraph goes on without a new label or article. A bank detail alone is no payment passage.
Pure, no I/O.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.domain.document_fields import ReadField
from docsearch.domain.document_lists import PAYMENT_TERMS
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import ContractContext, PageFinds, has_word
from docsearch.fields.contracts.labels import (
    PAYMENT_HEADING_WORDS,
    PAYMENT_MAX_CHARS,
    PAYMENT_MIXED_WORDS,
)
from docsearch.fields.finders import Found
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold
from docsearch.fields.titles import ARTICLE_RE
from docsearch.text.normalize import to_nfc

LONG_PASSAGE: Final = "long_passage"
OPEN_PASSAGE: Final = "open_passage"
_SENTENCE_END: Final = (".", ";", "!", "?")
_HEADING_MAX_CHARS: Final = 120
# Folded: "Thanh toán:", "Thanh toán tiền thuê:", "3.2. Phương thức thanh toán:".
_LABEL_RE: Final = re.compile(
    r"(?:[\-+*\u2022]\s*|\d{1,2}(?:\.\d{1,2})*[.)]?\s+)?"
    r"(?:(?:phuong thuc|hinh thuc|thoi han|dieu khoan|dieu kien|tien do)\s+)?"
    r"thanh toan(?:\s+[a-z]+){0,3}\s*:"
)
_NEW_LABEL_RE: Final = re.compile(r"[^:]{1,40}:")
_WS_RE: Final = re.compile(r"\s+")


def _folded(pf: PageFinds, index: int) -> str:
    return fold(pf.lines[index].text.strip())


def _is_heading(folded: str) -> bool:
    return ARTICLE_RE.match(folded) is not None


def _next_article(pf: PageFinds, first: int) -> int | None:
    """The index of the next article heading from line ``first``, or None: the page ends first."""
    for index in range(first, len(pf.lines)):
        if _is_heading(_folded(pf, index)):
            return index
    return None


def _found(pf: PageFinds, start: int, end: int, *, is_open: bool) -> Found | None:
    """The passage ``[start, end)`` with its doubts, or None when it is empty."""
    begin, stop = strip_span(pf.page.text, start, end)
    if begin >= stop:
        return None
    doubts = [OPEN_PASSAGE] if is_open else []
    if stop - begin > PAYMENT_MAX_CHARS:
        stop = begin + PAYMENT_MAX_CHARS
        doubts.append(LONG_PASSAGE)
    value = _WS_RE.sub(" ", to_nfc(pf.page.text[begin:stop])).strip()
    return make_found(value, pf.page, begin, stop, doubts)


def _under_heading(pf: PageFinds, index: int) -> Found | None:
    """The passage of the payment article whose heading is line ``index``."""
    first = index + 1
    after = _next_article(pf, first)
    last = len(pf.lines) if after is None else after
    if has_word(_folded(pf, index), PAYMENT_MIXED_WORDS):
        labels = (at for at in range(first, last) if _LABEL_RE.match(_folded(pf, at)))
        first = next(labels, first)
    if first >= last:
        return None
    end = pf.lines[last - 1].end
    return _found(pf, pf.lines[first].start, end, is_open=after is None)


def _after_label(pf: PageFinds, index: int) -> Found | None:
    """The paragraph after the payment label on line ``index``."""
    line = pf.lines[index]
    lead = len(line.text) - len(line.text.lstrip())
    match = _LABEL_RE.match(_folded(pf, index))
    if match is None:
        return None
    start, last = line.start + lead + match.end(), index
    has_text = bool(line.text[lead + match.end() :].strip())
    while last + 1 < len(pf.lines) and not _starts_new(_folded(pf, last + 1)):
        if has_text and pf.lines[last].text.rstrip().endswith(_SENTENCE_END):
            break
        last, has_text = last + 1, True
    goes_on = last + 1 < len(pf.lines) and not _starts_new(_folded(pf, last + 1))
    return _found(pf, start, pf.lines[last].end, is_open=goes_on)


def _starts_new(folded: str) -> bool:
    """True for a line that begins a new article or a new labelled line."""
    return _is_heading(folded) or _NEW_LABEL_RE.match(folded) is not None


def _first_passage(ctx: ContractContext) -> Found | None:
    """The passage of the first payment article, else the paragraph of the first payment label."""
    for pf in ctx.pages:
        for index in range(len(pf.lines)):
            folded = _folded(pf, index)
            if (
                _is_heading(folded)
                and len(folded) <= _HEADING_MAX_CHARS
                and has_word(folded, PAYMENT_HEADING_WORDS)
            ):
                found = _under_heading(pf, index)
                if found is not None:
                    return found
    for pf in ctx.pages:
        for index in range(len(pf.lines)):
            found = _after_label(pf, index)
            if found is not None:
                return found
    return None


def read_payment(ctx: ContractContext) -> list[ReadField]:
    """The payment passage of the contract, as written."""
    found = _first_passage(ctx)
    if found is None:
        return []
    level, reasons = judge(found, source=ctx.source, labelled=True)
    return [to_field(PAYMENT_TERMS, found, level, reasons)]
