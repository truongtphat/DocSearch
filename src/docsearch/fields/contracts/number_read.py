"""The labelled numbers of a contract header (M15-T08, M15-T44): the candidates after the number
labels, the scope of the labels and the number run of a candidate. A number is kept when it is on
page 1 inside the header, or above the title on a line that starts with a number label; an account,
a telephone or an ID number is never one. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import PageText
from docsearch.fields.contracts.context import ContractContext, line_at
from docsearch.fields.contracts.number_line import LABEL_TAIL_RE, label_tail_numbers
from docsearch.fields.contracts.scan_repair import joined_number, repair_number
from docsearch.fields.finders import Found, Line, find_numbers
from docsearch.fields.finders.base import make_found
from docsearch.fields.matching import fold, starts_with_any

# A contract number is one run of characters ("12/2026/HĐMB-ABC", "HD.25.0012/X-1", "01/HĐKT"),
# with at most one space at a slash or a hyphen. It holds a digit, a letter and a separator.
_NUMBER_RUN_RE: Final = re.compile(r"[^\s/\-]*(?:\s?[/\-]\s?[^\s/\-]+)*")
_SEPARATOR_RE: Final = re.compile(r"[/.\-]")
# A number that is no contract number, on a line that starts like one (folded text).
_OTHER_NUMBER_RE: Final = re.compile(r"so (?:tai khoan|dien thoai|fax|cccd|cmnd|cmt)(?!\w)")
# A number of digits only ("2026-0098") is a contract number; a date with separators is not.
_DATE_RE: Final = re.compile(r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}")
_BLANK_RE: Final = re.compile(r"\.{2,}|[\u2026_]")  # a form that is not filled in
TRAILING_TEXT: Final = "trailing_text"  # doubt: more words follow the number on its line
_STOP_CHARS: Final = ".,;:"


@dataclass(frozen=True, slots=True)
class NumberScope:
    """How the number labels are read. ``multi_word``: labels of more than one word ("Mã hợp đồng
    vận tải:") count too (M15-T44). ``line_start``: a number in the header must start its line."""

    multi_word: bool = False
    line_start: bool = False


def starts_number_label(text: str, labels: Sequence[str], multi_word: bool) -> bool:
    """True when the line starts with one of ``labels``, or with a multi-word number label. An
    account, a telephone or an ID number ("Số tài khoản:") is no contract number."""
    folded = fold(text.strip())
    if _OTHER_NUMBER_RE.match(folded) is not None:
        return False
    if starts_with_any(folded, tuple(labels)):
        return True
    return multi_word and LABEL_TAIL_RE.match(folded) is not None


def _in_header(
    ctx: ContractContext,
    found: Found,
    labels: Sequence[str],
    opts: NumberScope,
    span: tuple[int, int] | None,
) -> bool:
    """True when ``found`` is on page 1, inside the header (``span``), or above the title on a line
    that starts with a number label (M15-T44): the licence number of a letterhead or a law does
    not. With ``opts.line_start`` a number inside the header must start its line too (appendix)."""
    first = ctx.first()
    if span is None or first is None or found.page != 1:
        return False
    line: Line | None = line_at(first.lines, found.span.start)
    if line is None:
        return False
    labelled = starts_number_label(line.text, labels, opts.multi_word)
    if span[0] <= found.span.start < span[1]:
        return labelled or not opts.line_start
    return found.span.start < span[0] and labelled


def _without_stop(found: Found, page: PageText) -> Found:
    """The number without the full stop or comma that ends the sentence it stands in."""
    stop = found.span.end
    while stop > found.span.start and page.text[stop - 1] in _STOP_CHARS:
        stop -= 1
    if stop == found.span.end:
        return found
    return make_found(
        page.text[found.span.start : stop], page, found.span.start, stop, found.doubts
    )


def _is_number(run: str) -> bool:
    """True when ``run`` can be a contract number: a digit, a separator, not blank, not a date."""
    return (
        run[:1].isalnum()  # "...../HĐKT-01": the number itself is still blank
        and _BLANK_RE.search(run) is None
        and _SEPARATOR_RE.search(run) is not None
        and any(ch.isdigit() for ch in run)
        and not (not any(ch.isalpha() for ch in run) and _DATE_RE.fullmatch(run) is not None)
    )


def _number_run(found: Found, page: PageText, source: RecordSource) -> Found | None:
    """The number itself: the first run of ``found``, or None when it is no contract number.

    Words after the run (an address such as "12/3A Nguyễn Trãi") give the doubt ``trailing_text``.
    On a scan the pieces OCR split apart are one number (M15-T40): the whole passage is the run.
    """
    joined = joined_number(found.raw) if source is RecordSource.SCAN else None
    if joined is not None:
        return found if _is_number(joined) else None
    match = _NUMBER_RUN_RE.match(found.raw)
    run = "" if match is None else match.group()
    if not _is_number(run):
        return None
    if len(run) == len(found.raw):
        return found
    start = found.span.start
    return make_found(run, page, start, start + len(run), (*found.doubts, TRAILING_TEXT))


def number_candidates(
    ctx: ContractContext,
    labels: Sequence[str],
    opts: NumberScope,
    span: tuple[int, int] | None,
) -> list[Found]:
    """The numbers of the header after ``labels``, in page order; ``span`` is the header offsets."""
    first = ctx.first()
    if first is None:
        return []
    items = list(find_numbers(first.page, labels))
    if opts.multi_word:
        items += label_tail_numbers(first.page)
    kept: list[Found] = []
    for item in sorted(items, key=lambda found: found.span.start):
        run = _number_run(_without_stop(item, first.page), first.page, ctx.source)
        if run is not None and _in_header(ctx, run, labels, opts, span):
            kept.append(repair_number(_without_stop(run, first.page), ctx.source))
    return kept
