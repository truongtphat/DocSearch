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

type _Mark = str | tuple[int, ...]  # a bullet, or the parts of a number

LONG_PASSAGE: Final = "long_passage"
OPEN_PASSAGE: Final = "open_passage"
_SENTENCE_END: Final = (".", ";", "!", "?")
_HEADING_MAX_CHARS: Final = 120
# Folded: "Thanh toán:", "Thanh toán tiền thuê:", "3.2. Phương thức thanh toán:".
_LABEL_RE: Final = re.compile(
    r"(?:[\-+*\u2022]\s*|\d{1,2}(?:\.\d{1,2})*[.)]?\s+)?"
    r"(?:(?:phuong thuc|hinh thuc|thoi han|dieu khoan|dieu kien|tien do)\s+)?"
    r"(?:thanh toan(?:\s+[a-z]+){0,3}|payment terms|terms of payment)\s*:"
)
_NEW_LABEL_RE: Final = re.compile(r"[^:]{1,40}:")
ARTICLE_LEVEL: Final = 2
_LEVEL_ONE_RE: Final = re.compile(r"(?:muc|phan|chuong)\s*[\divxl]+\b|[ivx]{1,4}[.)](?=\s)")
_LEVEL_THREE_RE: Final = re.compile(r"khoan\s*\d|\d{1,2}(?:\.\d{1,2})*[.)](?=\s)")
# The mark of a listed line: a bullet or a number ("-", "2.", "4.1)").
_MARK_RE: Final = re.compile(
    r"(?:(?P<bullet>[\-+*\u2022])|(?P<number>\d{1,2}(?:\.\d{1,2})*)[.)])\s+"
)
# The number of a label line may stand without its full stop: "4 Thanh toán:".
_LABEL_NUMBER_RE: Final = re.compile(r"(?P<number>\d{1,2}(?:\.\d{1,2})*)\s+")
_WS_RE: Final = re.compile(r"\s+")


def _folded(pf: PageFinds, index: int) -> str:
    return fold(pf.lines[index].text.strip())


def _heading_level(folded: str) -> int | None:
    """The level of a body heading: 1 for a part, chapter or roman numeral, 2 for an article,
    3 for a clause ("Khoản 2") or a numbered line ("2. ..."). None for any other line."""
    if _LEVEL_ONE_RE.match(folded) is not None:
        return 1
    if ARTICLE_RE.match(folded) is not None:
        return 2
    if _LEVEL_THREE_RE.match(folded) is not None:
        return 3
    return None


def _is_heading(folded: str) -> bool:
    """A heading that may name a payment article: a part or an article, not a numbered line."""
    level = _heading_level(folded)
    return level is not None and level <= ARTICLE_LEVEL


def _next_heading(pf: PageFinds, first: int, level: int) -> int | None:
    """The index of the next heading of ``level`` or higher from line ``first``, or None.

    A passage runs to the next heading of its own level or a higher one (a lower number); a
    numbered line inside it does not end it. None when the page ends first.
    """
    for index in range(first, len(pf.lines)):
        found = _heading_level(_folded(pf, index))
        if found is not None and found <= level:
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
    level = _heading_level(_folded(pf, index)) or ARTICLE_LEVEL
    after = _next_heading(pf, first, level)
    last = len(pf.lines) if after is None else after
    if has_word(_folded(pf, index), PAYMENT_MIXED_WORDS):
        labels = (at for at in range(first, last) if _LABEL_RE.match(_folded(pf, at)))
        first = next(labels, first)
    if first >= last:
        return None
    end = pf.lines[last - 1].end
    return _found(pf, pf.lines[first].start, end, is_open=after is None)


def _after_label(pf: PageFinds, index: int) -> Found | None:
    """The paragraph after the payment label on line ``index``, with the list that belongs to it."""
    line = pf.lines[index]
    lead = len(line.text) - len(line.text.lstrip())
    match = _LABEL_RE.match(_folded(pf, index))
    if match is None:
        return None
    start, last = line.start + lead + match.end(), index
    has_text = bool(line.text[lead + match.end() :].strip())
    own, previous, is_open = _label_mark(_folded(pf, index)), None, False
    while last + 1 < len(pf.lines):
        folded = _folded(pf, last + 1)
        mark = _mark(folded)
        if mark is not None and not _is_heading(folded):
            if not _belongs(own, previous, mark):
                is_open = previous is not None and mark == _next_mark(previous)
                break
            previous = mark
        elif _starts_new(folded):
            break
        elif has_text and _ends_sentence(pf, last):
            is_open = True
            break
        last, has_text = last + 1, True
    return _found(pf, start, pf.lines[last].end, is_open=is_open)


def _mark(folded: str) -> _Mark | None:
    """The mark of a listed line: the bullet, or the parts of the number; None for other lines."""
    match = _MARK_RE.match(folded)
    if match is None:
        return None
    return match["bullet"] or _parts(match["number"])


def _label_mark(folded: str) -> _Mark | None:
    bare = _LABEL_NUMBER_RE.match(folded)
    return _mark(folded) if bare is None else _parts(bare["number"])


def _parts(number: str) -> tuple[int, ...]:
    return tuple(int(part) for part in number.split("."))


def _next_mark(mark: _Mark) -> _Mark:
    """The mark of the next line of the same list: "4.1" gives "4.2"; a bullet stays."""
    return mark if isinstance(mark, str) else (*mark[:-1], mark[-1] + 1)


def _belongs(own: _Mark | None, previous: _Mark | None, mark: _Mark) -> bool:
    """True when a listed line is part of the passage of a label whose own mark is ``own``.

    The line after the label in the label's own list ("5." after "4. Thanh toán:") is another
    matter. A part of the label's number ("4.1."), the first line of a new list and the line after
    ``previous`` belong to it.
    """
    if own is not None and mark == _next_mark(own):
        return False
    if isinstance(mark, str):
        return True
    if isinstance(own, tuple) and len(mark) > len(own) and mark[: len(own)] == own:
        return True
    return mark[-1] == 1 or (previous is not None and mark == _next_mark(previous))


def _ends_sentence(pf: PageFinds, index: int) -> bool:
    return pf.lines[index].text.rstrip().endswith(_SENTENCE_END)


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
