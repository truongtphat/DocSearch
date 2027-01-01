"""Payment passage of a contract (M15-T08, M15-T47): the payment sentence, as written.

Under an article heading that names a payment ("Điều 3. Phương thức thanh toán", "Tiền lương") the
passage is the first payment sentence of the article: the first sentence that says who pays, when,
how or in which parts (see ``payment_units``), run on with the list that belongs to it. A
sentence that names a payment but says none of these (a returned good, a late payment and its
consequence, the documents or the currency of a payment) is no passage. When the heading names a
price too ("Giá hợp đồng và phương thức thanh toán"), the passage starts at the first payment
label below it. Without such a heading it is the paragraph after a label ("Thanh toán:",
"Phương thức thanh toán:", "Payment terms / Điều kiện thanh toán:"), or the run of payment
sentences that the label starts.

A second payment sentence under the same heading makes the first one to check
(``several_payments``).
A sentence cut at the end of its page is read on the next page and is to check
(``passage_next_page``). The passage is kept as written, with its white space collapsed. It gets
the doubt ``long_passage`` when it is cut at 1,000 characters, and ``open_passage`` when its end is
not certain: the page ends first, or a paragraph goes on without a new label or article. A bank
detail alone is no payment passage.

No payment passage is sure (D-132): one that has no other doubt gets ``confirm_payment``, because on
contracts with new layouts the rules cannot yet tell the payment of the price from a side payment.
Pure, no I/O.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Final

from docsearch.domain.document_fields import FieldLevel, ReadField
from docsearch.domain.document_lists import PAYMENT_TERMS
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import ContractContext, PageFinds, has_word
from docsearch.fields.contracts.labels import (
    PAYMENT_HEADING_WORDS,
    PAYMENT_MAX_CHARS,
    PAYMENT_MIXED_WORDS,
)
from docsearch.fields.contracts.payment_marks import belongs, label_mark, mark_of, next_mark
from docsearch.fields.contracts.payment_units import (
    Group,
    continuation_end,
    passage_groups,
)
from docsearch.fields.finders import Found
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold
from docsearch.fields.titles import ARTICLE_RE
from docsearch.text.normalize import to_nfc

LONG_PASSAGE: Final = "long_passage"
OPEN_PASSAGE: Final = "open_passage"
# Two payment sentences under one heading: the passage is the first, and it is to check.
SEVERAL_PAYMENTS: Final = "several_payments"
# A payment sentence that is not sure (no payer paying, or no when or how): the value to check.
UNSURE_PAYMENT: Final = "unsure_payment"
# A sentence cut at the end of its page: its value is joined with the top of the next page.
NEXT_PAGE_PASSAGE: Final = "passage_next_page"
# The only doubt of a passage the rules have no other doubt about: a person confirms it (D-132).
CONFIRM_PAYMENT: Final = "confirm_payment"
_SENTENCE_END: Final = (".", ";", "!", "?")
_HEADING_MAX_CHARS: Final = 120
# Folded: "Thanh toán:", "Thanh toán tiền thuê:", "3.2. Phương thức thanh toán:",
# "Payment terms / Điều kiện thanh toán:".
_LABEL_RE: Final = re.compile(
    r"(?:[\-+*\u2022]\s*|\d{1,2}(?:\.\d{1,2})*[.)]?\s+)?"
    r"(?:(?:phuong thuc|hinh thuc|thoi han|dieu khoan|dieu kien|tien do)\s+)?"
    r"(?:thanh toan(?:\s+[a-z]+){0,3}|payment terms(?:\s*/\s*(?:dieu kien\s+)?thanh toan)?"
    r"|terms of payment)\s*:"
)
_NEW_LABEL_RE: Final = re.compile(r"[^:]{1,40}:")
ARTICLE_LEVEL: Final = 2
_LEVEL_ONE_RE: Final = re.compile(r"(?:muc|phan|chuong)\s*[\divxl]+\b|[ivx]{1,4}[.)](?=\s)")
_LEVEL_THREE_RE: Final = re.compile(r"khoan\s*\d|\d{1,2}(?:\.\d{1,2})*[.)](?=\s)")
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


def _found(
    pf: PageFinds, start: int, end: int, *, is_open: bool, extra: tuple[str, ...] = ()
) -> Found | None:
    """The passage ``[start, end)`` with its doubts, or None when it is empty."""
    begin, stop = strip_span(pf.page.text, start, end)
    if begin >= stop:
        return None
    doubts = [OPEN_PASSAGE] if is_open else []
    doubts.extend(extra)
    if stop - begin > PAYMENT_MAX_CHARS:
        stop = begin + PAYMENT_MAX_CHARS
        doubts.append(LONG_PASSAGE)
    value = _WS_RE.sub(" ", to_nfc(pf.page.text[begin:stop])).strip()
    return make_found(value, pf.page, begin, stop, doubts)


def _cut_by_page(group: Group, *, is_open: bool) -> bool:
    """True when a sentence goes on at the end of the page: its rest is on the next page."""
    return is_open and not group.closed


def _next_page_end(nxt: PageFinds | None) -> int | None:
    """The end of the sentence that goes on at the top of the next page, before its heading."""
    if nxt is None:
        return None
    heading = _next_heading(nxt, 0, ARTICLE_LEVEL + 1)
    return continuation_end(nxt, len(nxt.lines) if heading is None else heading)


def _across_pages(
    pf: PageFinds, group: Group, nxt: PageFinds | None, *, extra: tuple[str, ...]
) -> Found | None:
    """A sentence cut at the end of its page, read to its end on the next page: the value is the
    whole sentence, the raw passage and its span are the part on this page, and it is to check."""
    end = _next_page_end(nxt)
    if nxt is None or end is None:
        return None
    rest = nxt.page.text[nxt.lines[0].start : end]
    head = _WS_RE.sub(" ", to_nfc(pf.page.text[group.start : group.end])).strip()
    value = _WS_RE.sub(" ", f"{head} {to_nfc(rest)}").strip()
    if len(value) > PAYMENT_MAX_CHARS:
        value = value[:PAYMENT_MAX_CHARS].rstrip()
        extra = (*extra, LONG_PASSAGE)
    return make_found(value, pf.page, group.start, group.end, (*extra, NEXT_PAGE_PASSAGE))


def _first_payment(
    pf: PageFinds, first: int, last: int, *, is_open: bool, nxt: PageFinds | None
) -> Found | None:
    """The first payment sentence of the body; a second one makes it to check."""
    groups = passage_groups(pf, first, last)
    payments = [group for group in groups if group.payment]
    extra: tuple[str, ...] = (SEVERAL_PAYMENTS,) if len(payments) > 1 else ()
    if not payments:
        payments = [group for group in groups if group.unsure][:1]
        extra = (UNSURE_PAYMENT,)
    if not payments:
        return None
    if _cut_by_page(payments[0], is_open=is_open):
        return _across_pages(pf, payments[0], nxt, extra=extra)
    return _found(pf, payments[0].start, payments[0].end, is_open=is_open, extra=extra)


def _in_run(pf: PageFinds, group: Group) -> bool:
    """True when a group goes on a run from a label: a sure payment term, or a sentence that
    opens with a payment label (its words are the label's, whatever they say)."""
    if group.payment:
        return True
    return group.unsure and _LABEL_RE.match(fold(pf.page.text[group.start : group.end])) is not None


def _labelled_run(
    pf: PageFinds, label: int, last: int, *, is_open: bool, nxt: PageFinds | None
) -> Found | None:
    """The run of payment sentences from the label on line ``label``: a label starts a run
    that goes on while the sentences are payment terms (each label line one of them)."""
    run: list[Group] = []
    for group in passage_groups(pf, label, last, labelled=True):
        if not _in_run(pf, group):
            break
        run.append(group)
    if not run:
        return None
    extra = (SEVERAL_PAYMENTS,) if len(run) > 1 else ()
    if _cut_by_page(run[-1], is_open=is_open):
        return _across_pages(pf, run[-1], nxt, extra=extra)
    return _found(pf, run[0].start, run[-1].end, is_open=is_open, extra=extra)


def _run_end(pf: PageFinds, index: int, last: int) -> int | None:
    """The end of the payment sentences that the label on line ``index`` starts, within lines
    ``index`` to ``last``; None when the label line is not a payment sentence."""
    end: int | None = None
    for group in passage_groups(pf, index, last + 1, labelled=True):
        if not _in_run(pf, group):
            break
        end = group.end
    return end


def _under_heading(pf: PageFinds, index: int, nxt: PageFinds | None) -> Found | None:
    """The passage of the payment article whose heading is line ``index``."""
    first = index + 1
    level = _heading_level(_folded(pf, index)) or ARTICLE_LEVEL
    after = _next_heading(pf, first, level)
    last = len(pf.lines) if after is None else after
    if first >= last:
        return None
    if has_word(_folded(pf, index), PAYMENT_MIXED_WORDS):
        label = next((at for at in range(first, last) if _LABEL_RE.match(_folded(pf, at))), None)
        if label is not None:
            return _labelled_run(pf, label, last, is_open=after is None, nxt=nxt)
    return _first_payment(pf, first, last, is_open=after is None, nxt=nxt)


def _after_label(pf: PageFinds, index: int) -> Found | None:
    """The paragraph after the payment label on line ``index``, with the list that belongs to it."""
    line = pf.lines[index]
    lead = len(line.text) - len(line.text.lstrip())
    match = _LABEL_RE.match(_folded(pf, index))
    if match is None:
        return None
    start, last = line.start + lead + match.end(), index
    has_text = bool(line.text[lead + match.end() :].strip())
    own, previous, is_open = label_mark(_folded(pf, index)), None, False
    while last + 1 < len(pf.lines):
        folded = _folded(pf, last + 1)
        mark = mark_of(folded)
        if mark is not None and not _is_heading(folded):
            if not belongs(own, previous, mark):
                is_open = previous is not None and mark == next_mark(previous)
                break
            previous = mark
        elif _starts_new(folded):
            break
        elif has_text and _ends_sentence(pf, last):
            is_open = True
            break
        last, has_text = last + 1, True
    end = _run_end(pf, index, last)
    if end is None:
        return None
    return _found(pf, start, end, is_open=is_open)


def _ends_sentence(pf: PageFinds, index: int) -> bool:
    return pf.lines[index].text.rstrip().endswith(_SENTENCE_END)


def _starts_new(folded: str) -> bool:
    """True for a line that begins a new article or a new labelled line."""
    return _is_heading(folded) or _NEW_LABEL_RE.match(folded) is not None


def _first_passage(ctx: ContractContext) -> Found | None:
    """The passage of the first payment article, else the paragraph of the first payment label."""
    for number, pf in enumerate(ctx.pages):
        nxt = ctx.pages[number + 1] if number + 1 < len(ctx.pages) else None
        for index in range(len(pf.lines)):
            folded = _folded(pf, index)
            if (
                _is_heading(folded)
                and len(folded) <= _HEADING_MAX_CHARS
                and has_word(folded, PAYMENT_HEADING_WORDS)
            ):
                found = _under_heading(pf, index, nxt)
                if found is not None:
                    return found
    for pf in ctx.pages:
        for index in range(len(pf.lines)):
            found = _after_label(pf, index)
            if found is not None:
                return found
    return None


def read_payment(ctx: ContractContext) -> list[ReadField]:
    """The payment passage of the contract, as written; always to check."""
    found = _first_passage(ctx)
    if found is None:
        return []
    level, reasons = judge(found, source=ctx.source, labelled=True)
    if level is FieldLevel.SURE:
        confirm = replace(found, doubts=(CONFIRM_PAYMENT,))
        level, reasons = judge(confirm, source=ctx.source, labelled=True)
    return [to_field(PAYMENT_TERMS, found, level, reasons)]
