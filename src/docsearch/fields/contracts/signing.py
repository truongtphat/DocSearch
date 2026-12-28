"""Signing date of a contract (M15-T40, moved from ``heading`` to keep it short). Pure, no I/O.

A date on a line that names the signing, or a place and date line, before the first article, and
not on a line of another paper. A "Căn cứ" paragraph has no signing line; the date of a "Hôm nay"
line comes first. Levels come only from ``judge``.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.domain.document_fields import ReadField
from docsearch.domain.document_lists import SIGNING_DATE
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import ContractContext, PageFinds, has_word, line_at
from docsearch.fields.contracts.labels import NOT_SIGNING_WORDS, SIGNING_PHRASES
from docsearch.fields.finders import Found
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.titles import ARTICLE_RE, PARTY_START

_PLACE_DATE_RE: Final = re.compile(  # on folded text: "Thành phố X, ngày ..." or "X, 27/05/2026."
    r"^[^,]{1,80},\s*(?:ngay\b|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}\s*\.?$)"
)
# A line that starts with the signing label: "Ngày ký: ...", "Date of signing / ..." (M15-T44).
_SIGNING_LABEL_RE: Final = re.compile(r"(?:ngay ky|date of signing)(?!\w)")
_SIGNING_PHRASES_FOLDED: Final = tuple(p for p in SIGNING_PHRASES if p != "hôm nay")
_HOM_NAY: Final = "hôm nay"
# A line that is only a place and a date, or that speaks of this contract, ends a "Căn cứ"
# paragraph that has no full stop (on folded text).
_AFTER_BASIS_RE: Final = re.compile(
    r"[^,]{1,80},\s*ngay\s+\d{1,2}(?:\s+thang\s+|[/.\-])\d{1,2}(?:\s+nam\s+|[/.\-])\d{4}\s*\.?$"
    r"|hop dong nay\b"
)
_BASIS: Final = "căn cứ"  # the paragraph of the basis of a contract (M15-T40)


def _is_signing_line(folded: str) -> bool:
    """A line that names the signing, or a place and date line; never a line of another paper."""
    if starts_with_any(folded.strip(), (_HOM_NAY,)):
        return True
    if has_word(folded, NOT_SIGNING_WORDS):
        return False
    if _PLACE_DATE_RE.match(folded) is not None or _SIGNING_LABEL_RE.match(folded.strip()):
        return True
    return has_word(folded, _SIGNING_PHRASES_FOLDED)


def _starts_paragraph(folded: str) -> bool:
    """A line that cannot go on a "Căn cứ" paragraph."""
    return (
        starts_with_any(folded, (*PARTY_START, _HOM_NAY))
        or ARTICLE_RE.match(folded) is not None
        or _AFTER_BASIS_RE.match(folded) is not None
    )


def _basis_starts(ctx: ContractContext) -> set[tuple[int, int]]:
    """``(page, offset)`` of each line of a "Căn cứ" paragraph before the first article (M15-T40).

    The paragraph starts at a "Căn cứ" line and ends at the first line that ends with "." or ";";
    a line that starts a paragraph ("Hôm nay", a party, an article, a place and date line,
    "Hợp đồng này") ends it before that line.
    """
    starts: set[tuple[int, int]] = set()
    open_paragraph = False
    for pf in ctx.pages:
        for line in pf.lines:
            if pf.first_article is not None and line.start >= pf.first_article:
                break
            folded = fold(line.text.strip())
            if starts_with_any(folded, (_BASIS,)):
                open_paragraph = True
            elif _starts_paragraph(folded):
                open_paragraph = False
            if open_paragraph:
                starts.add((pf.page.number, line.start))
                open_paragraph = not folded.endswith((".", ";"))
        if pf.first_article is not None:
            break
    return starts


def _signing_candidates(ctx: ContractContext) -> list[Found]:
    """The dates that stand on a signing line, before the first article: a date of a "Hôm nay"
    line first, then the others in page order. A "Căn cứ" paragraph has no signing line."""
    basis = _basis_starts(ctx)
    marked: list[tuple[bool, Found]] = []
    for pf in ctx.pages:
        marked += _page_signing(pf, basis)
        if pf.first_article is not None:
            break
    return [found for _today, found in sorted(marked, key=lambda item: not item[0])]


def _page_signing(pf: PageFinds, basis: set[tuple[int, int]]) -> list[tuple[bool, Found]]:
    """The dates of the page on a signing line, each marked True when its line is "Hôm nay"."""
    marked: list[tuple[bool, Found]] = []
    for date in pf.dates:
        line = line_at(pf.lines, date.span.start)
        if line is None or (pf.first_article is not None and line.start >= pf.first_article):
            continue
        if (pf.page.number, line.start) in basis:
            continue
        folded = fold(line.text)
        if _is_signing_line(folded):
            marked.append((starts_with_any(folded.strip(), (_HOM_NAY,)), date))
    return marked


def read_signing_date(ctx: ContractContext) -> list[ReadField]:
    """The signing date: the first qualifying date; a second one with the same value confirms."""
    candidates = _signing_candidates(ctx)
    if not candidates:
        return []
    main, others = candidates[0], candidates[1:]
    agrees = True if any(item.value == main.value for item in others) else None
    level, reasons = judge(main, source=ctx.source, labelled=True, rivals=others, agrees=agrees)
    return [to_field(SIGNING_DATE, main, level, reasons)]
