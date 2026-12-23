"""Heading fields of a contract (M15-T08): title, contract number, signing date, appendix reference.

The title is the title block of ``titles.py``, joined over its lines as written. The contract
number is a labelled number in the header (before the first party, article or preamble sentence);
an appendix has no contract number of its own and names the main contract instead. The signing
date is a date on a line that names the signing, or a place and date line, before the first
article, and not on a line of another paper. Levels come only from ``judge``. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Final

from docsearch.domain.document_fields import ReadField, RecordSource
from docsearch.domain.document_lists import APPENDIX_OF, CONTRACT_NUMBER, SIGNING_DATE, TITLE
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import (
    ContractContext,
    PageFinds,
    has_word,
    line_at,
)
from docsearch.fields.contracts.labels import (
    APPENDIX_REFERENCE_LABELS,
    BODY_START_WORDS,
    NOT_SIGNING_WORDS,
    NUMBER_LABELS,
    SIGNING_PHRASES,
)
from docsearch.fields.finders import Found, Line, find_numbers
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.titles import (
    ARTICLE_RE,
    NUMBER_LABEL_RE,
    PARTY_START,
    Group,
    find_title,
    title_block,
)

# A contract number is one run of characters ("12/2026/HĐMB-ABC", "HD.25.0012/X-1", "01/HĐKT"),
# with at most one space at a slash or a hyphen. It holds a digit, a letter and a separator.
_NUMBER_RUN_RE: Final = re.compile(r"[^\s/\-]*(?:\s?[/\-]\s?[^\s/\-]+)*")
_SEPARATOR_RE: Final = re.compile(r"[/.\-]")
# A number of digits only ("2026-0098") is a contract number; a date with separators is not.
_DATE_RE: Final = re.compile(r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}")
_BLANK_RE: Final = re.compile(r"\.{2,}|[\u2026_]")  # a form that is not filled in
TRAILING_TEXT: Final = "trailing_text"  # doubt: more words follow the number on its line
_PLACE_DATE_RE: Final = re.compile(r"^[^,]{1,80},\s*ngay\b")  # on folded text
_SIGNING_PHRASES_FOLDED: Final = tuple(p for p in SIGNING_PHRASES if p != "hôm nay")
_HOM_NAY: Final = "hôm nay"
_COLLAPSE_RE: Final = re.compile(r"\s+")
_STOP_CHARS: Final = ".,;:"
# OCR reads the capital letter Đ as D: "HĐMB" comes out "HDMB" on a scan. Only on scans.
_OCR_HD_RE: Final = re.compile(r"\bHD(?=[A-Z-])")
OCR_LETTER: Final = "ocr_letter"  # doubt: a letter of the value was read as another letter


def _collapse(text: str) -> str:
    return _COLLAPSE_RE.sub(" ", text).strip()


def title_group(ctx: ContractContext) -> Group | None:
    """What the title of page 1 is about, or None when there is no title."""
    first = ctx.first()
    if first is None:
        return None
    head = find_title(first.page)
    return None if head is None else head.group


def _header_end(ctx: ContractContext) -> tuple[int, int] | None:
    """``(start, end)`` offsets of the header on page 1: the title line to the first body line.

    The header ends at a party, an article heading or a preamble sentence, or at the end of page 1.
    None when page 1 has no title.
    """
    first = ctx.first()
    if first is None:
        return None
    head = find_title(first.page)
    if head is None or head.position >= len(first.lines):
        return None
    start = first.lines[head.position].start
    end = len(first.page.text)
    for line in first.lines[head.position + 1 :]:
        folded = fold(line.text.strip())
        if starts_with_any(folded, PARTY_START + BODY_START_WORDS) or ARTICLE_RE.match(folded):
            end = line.start
            break
    return start, end


def _title_lines(first: PageFinds) -> list[Line]:
    """The lines of the title block that are title text: a line with a colon or a number ends it.

    ``title_block`` counts folded lines; the same lines are taken from the page by position, and
    a mismatch gives no title rather than a wrong one.
    """
    head = find_title(first.page)
    if head is None:
        return []
    size = len(title_block(first.page))
    lines = list(first.lines[head.position : head.position + size])
    if len(lines) != size or not lines:
        return []
    kept = [lines[0]]
    for line in lines[1:]:
        if ":" in line.text or NUMBER_LABEL_RE.match(fold(line.text.strip())):
            break
        kept.append(line)
    return kept


def read_title(ctx: ContractContext) -> list[ReadField]:
    """The title block of page 1, joined over its lines as written; no number line."""
    first = ctx.first()
    if first is None:
        return []
    lines = _title_lines(first)
    if not lines:
        return []
    begin, stop = strip_span(first.page.text, lines[0].start, lines[-1].end)
    found = make_found(_collapse(first.page.text[begin:stop]), first.page, begin, stop)
    return [_single(TITLE, found, ctx, labelled=True)]


def _single(name: str, found: Found, ctx: ContractContext, *, labelled: bool) -> ReadField:
    level, reasons = judge(found, source=ctx.source, labelled=labelled)
    return to_field(name, found, level, reasons)


def _in_header(ctx: ContractContext, found: Found) -> bool:
    """True when ``found`` is on page 1, inside the header."""
    span = _header_end(ctx)
    return span is not None and found.page == 1 and span[0] <= found.span.start < span[1]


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


def _number_run(found: Found, page: PageText) -> Found | None:
    """The number itself: the first run of ``found``, or None when it is no contract number.

    Words after the run (an address such as "12/3A Nguyễn Trãi") give the doubt ``trailing_text``.
    """
    match = _NUMBER_RUN_RE.match(found.raw)
    run = "" if match is None else match.group()
    if (
        not run[:1].isalnum()  # "...../HĐKT-01": the number itself is still blank
        or _BLANK_RE.search(run) is not None
        or _SEPARATOR_RE.search(run) is None
        or not any(ch.isdigit() for ch in run)
        or (not any(ch.isalpha() for ch in run) and _DATE_RE.fullmatch(run) is not None)
    ):
        return None
    if len(run) == len(found.raw):
        return found
    start = found.span.start
    return make_found(run, page, start, start + len(run), (*found.doubts, TRAILING_TEXT))


def _number_candidates(ctx: ContractContext, labels: Sequence[str]) -> list[Found]:
    first = ctx.first()
    if first is None:
        return []
    kept: list[Found] = []
    for item in find_numbers(first.page, labels):
        run = _number_run(_without_stop(item, first.page), first.page)
        if run is not None and _in_header(ctx, run):
            kept.append(_scan_repair(_without_stop(run, first.page), ctx.source))
    return kept


def read_contract_number(ctx: ContractContext) -> list[ReadField]:
    """The labelled number of the contract in the header. An appendix has none of its own."""
    if title_group(ctx) is not Group.CONTRACT:
        return []
    candidates = _number_candidates(ctx, NUMBER_LABELS)
    if not candidates:
        return []
    main, rivals = candidates[0], candidates[1:]
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=rivals)
    return [to_field(CONTRACT_NUMBER, main, level, reasons)]


def read_appendix_of(ctx: ContractContext) -> list[ReadField]:
    """For an appendix: the number after "hợp đồng số" in the header, the main contract."""
    if title_group(ctx) is not Group.APPENDIX:
        return []
    candidates = _number_candidates(ctx, APPENDIX_REFERENCE_LABELS)
    if not candidates:
        return []
    main, rivals = candidates[0], candidates[1:]
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=rivals)
    return [to_field(APPENDIX_OF, main, level, reasons)]


def _is_signing_line(folded: str) -> bool:
    """A line that names the signing, or a place and date line; never a line of another paper."""
    if starts_with_any(folded.strip(), (_HOM_NAY,)):
        return True
    if has_word(folded, NOT_SIGNING_WORDS):
        return False
    if _PLACE_DATE_RE.match(folded) is not None:
        return True
    return has_word(folded, _SIGNING_PHRASES_FOLDED)


def _signing_candidates(ctx: ContractContext) -> list[Found]:
    """The dates that stand on a signing line, before the first article, in page order."""
    found: list[Found] = []
    for pf in ctx.pages:
        found += _page_signing(pf)
        if pf.first_article is not None:
            break
    return found


def _page_signing(pf: PageFinds) -> list[Found]:
    found: list[Found] = []
    for date in pf.dates:
        line = line_at(pf.lines, date.span.start)
        if line is None or (pf.first_article is not None and line.start >= pf.first_article):
            continue
        if _is_signing_line(fold(line.text)):
            found.append(date)
    return found


def read_signing_date(ctx: ContractContext) -> list[ReadField]:
    """The signing date: the first qualifying date; a second one with the same value confirms."""
    candidates = _signing_candidates(ctx)
    if not candidates:
        return []
    main, others = candidates[0], candidates[1:]
    agrees = True if any(item.value == main.value for item in others) else None
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=others, agrees=agrees)
    return [to_field(SIGNING_DATE, main, level, reasons)]


def read_heading(ctx: ContractContext) -> list[ReadField]:
    """Every heading field of the contract: title, contract number, appendix, signing date."""
    fields = read_title(ctx)
    fields += read_contract_number(ctx)
    fields += read_appendix_of(ctx)
    fields += read_signing_date(ctx)
    return fields


def _scan_repair(found: Found, source: RecordSource) -> Found:
    """On a scan, "HD" before a capital is read as "HĐ"; the value gets the doubt ``ocr_letter``.

    The raw passage stays as the scan has it. Text and Word are read as written.
    """
    if source is not RecordSource.SCAN or _OCR_HD_RE.search(found.raw) is None:
        return found
    value = _OCR_HD_RE.sub("HĐ", found.raw)
    return replace(found, value=value, doubts=(*found.doubts, OCR_LETTER))
