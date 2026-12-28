"""Heading fields of a contract (M15-T08): title, contract number, signing date, appendix reference.

The title is the title block of ``titles.py``, joined over its lines as written. The contract
number is a labelled number in the header (before the first party, article or preamble sentence);
an appendix has no contract number of its own and names the main contract instead. The signing
date is a date on a line that names the signing, or a place and date line, before the first
article, and not on a line of another paper. A "Căn cứ" paragraph has no signing line, and the
date of a "Hôm nay" line comes first (M15-T40). Levels come only from ``judge``. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.domain.document_fields import ReadField, RecordSource
from docsearch.domain.document_lists import APPENDIX_OF, CONTRACT_NUMBER, TITLE
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import (
    ContractContext,
    PageFinds,
)
from docsearch.fields.contracts.labels import (
    APPENDIX_REFERENCE_LABELS,
    BODY_START_WORDS,
    NUMBER_LABELS,
)
from docsearch.fields.contracts.scan_repair import (
    OCR_LETTER,
    joined_number,
    number_key,
    repair_found,
    repair_number,
)
from docsearch.fields.contracts.signing import read_signing_date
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
_COLLAPSE_RE: Final = re.compile(r"\s+")
_STOP_CHARS: Final = ".,;:"


def _collapse(text: str) -> str:
    return _COLLAPSE_RE.sub(" ", text).strip()


def title_group(ctx: ContractContext) -> Group | None:
    """What the title of page 1 is about, or None when there is no title."""
    first = ctx.first()
    if first is None:
        return None
    head = find_title(first.page)
    return None if head is None else head.group


def _body_starts(source: RecordSource, group: Group) -> tuple[str, ...]:
    """The words that end the header. In a scanned appendix a "Căn cứ" line stays in the header
    (M15-T40): it names the main contract again. In a contract it names laws and other papers."""
    if source is RecordSource.SCAN and group is Group.APPENDIX:
        return PARTY_START + tuple(word for word in BODY_START_WORDS if word != "căn cứ")
    return PARTY_START + BODY_START_WORDS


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
    body_starts = _body_starts(ctx.source, head.group)
    for line in first.lines[head.position + 1 :]:
        folded = fold(line.text.strip())
        if starts_with_any(folded, body_starts) or ARTICLE_RE.match(folded):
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
    return [_single(TITLE, repair_found(found, ctx.source), ctx, labelled=True)]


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


def _number_candidates(ctx: ContractContext, labels: Sequence[str]) -> list[Found]:
    first = ctx.first()
    if first is None:
        return []
    kept: list[Found] = []
    for item in find_numbers(first.page, labels):
        run = _number_run(_without_stop(item, first.page), first.page, ctx.source)
        if run is not None and _in_header(ctx, run):
            kept.append(repair_number(_without_stop(run, first.page), ctx.source))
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


def _repairs(found: Found) -> int:
    return found.doubts.count(OCR_LETTER)


def _main_and_rivals(candidates: list[Found], source: RecordSource) -> tuple[Found, list[Found]]:
    """The main find and its rivals. On a scan, two mentions of one number are one mention: the
    main one is the mention that needed the fewest repairs (M15-T40). Other numbers are rivals."""
    if source is not RecordSource.SCAN:
        return candidates[0], candidates[1:]
    key = number_key(str(candidates[0].value))
    same = [item for item in candidates if number_key(str(item.value)) == key]
    rivals = [item for item in candidates if number_key(str(item.value)) != key]
    return min(same, key=_repairs), rivals


def read_appendix_of(ctx: ContractContext) -> list[ReadField]:
    """For an appendix: the number after "hợp đồng số" in the header, the main contract."""
    if title_group(ctx) is not Group.APPENDIX:
        return []
    candidates = _number_candidates(ctx, APPENDIX_REFERENCE_LABELS)
    if not candidates:
        return []
    main, rivals = _main_and_rivals(candidates, ctx.source)
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=rivals)
    return [to_field(APPENDIX_OF, main, level, reasons)]


def read_heading(ctx: ContractContext) -> list[ReadField]:
    """Every heading field of the contract: title, contract number, appendix, signing date."""
    fields = read_title(ctx)
    fields += read_contract_number(ctx)
    fields += read_appendix_of(ctx)
    fields += read_signing_date(ctx)
    return fields
