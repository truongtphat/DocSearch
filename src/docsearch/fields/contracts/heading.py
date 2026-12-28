"""Heading fields of a contract (M15-T08): title, contract number, signing date, appendix reference.

The title is the title block of ``titles.py``, joined over its lines as written. The contract
number is a labelled number in the header (before the first party, article or preamble sentence);
an appendix names the main contract, and its own number must start its line. The signing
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
from docsearch.fields.contracts.number_read import (
    TRAILING_TEXT,  # noqa: F401 re-exported (tests, GUI)
    NumberScope,
    number_candidates,
)
from docsearch.fields.contracts.scan_repair import (
    OCR_LETTER,
    number_key,
    repair_found,
)
from docsearch.fields.contracts.signing import read_signing_date
from docsearch.fields.finders import Found, Line
from docsearch.fields.finders.base import make_found, strip_span
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.role_words import ROLE_WORDS
from docsearch.fields.titles import (
    ARTICLE_RE,
    NUMBER_LABEL_RE,
    PARTY_START,
    Group,
    find_title,
    title_block,
)

_COLLAPSE_RE: Final = re.compile(r"\s+")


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
    parties = PARTY_START + ROLE_WORDS
    if source is RecordSource.SCAN and group is Group.APPENDIX:
        return parties + tuple(word for word in BODY_START_WORDS if word != "căn cứ")
    return parties + BODY_START_WORDS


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


def _number_candidates(
    ctx: ContractContext, labels: Sequence[str], opts: NumberScope | None = None
) -> list[Found]:
    """The numbers of the header after ``labels``, in page order."""
    return number_candidates(ctx, labels, opts or NumberScope(), _header_end(ctx))


def read_contract_number(ctx: ContractContext) -> list[ReadField]:
    """The labelled number of the contract in the header. An appendix reads its own number only
    when the number starts its line (M15-T44); its main contract is read by ``read_appendix_of``."""
    group = title_group(ctx)
    if group not in (Group.CONTRACT, Group.APPENDIX):
        return []
    scope = NumberScope(multi_word=True, line_start=group is Group.APPENDIX)
    candidates = _number_candidates(ctx, NUMBER_LABELS, scope)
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
