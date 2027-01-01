"""The finds of a contract, computed once per document and shared by the field groups (M15-T08).

``build_context`` runs the finders of M15-T05 on every page: dates, amounts, amounts in words,
tax codes and parties, with the page lines and the offset of the first article. The field groups
read these finds; they never run a finder again. Helpers for lines, offsets and folded words live
here too. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.contracts.labels import TERM_OBJECT_WORDS, VALUE_LABELS
from docsearch.fields.finders import (
    AmountFound,
    Found,
    Line,
    PartyBlock,
    after_label,
    find_amount_in_words,
    find_amounts,
    find_dates,
    find_parties,
    find_tax_codes,
    page_lines_at,
)
from docsearch.fields.matching import fold
from docsearch.fields.titles import ARTICLE_RE


@dataclass(frozen=True, slots=True)
class PageFinds:
    """The finds of one page.

    Attributes:
        page: The page text.
        lines: The non-blank lines with their offsets.
        first_article: Offset of the first article heading on the page, or None.
        dates: Dates of the page, in order.
        amounts: Amounts of the page, value labels included (see ``labels.VALUE_LABELS``).
        words: Amounts written in words ("Bằng chữ").
        tax_codes: Tax codes written after a tax-code label.
        parties: Parties of the page, in order.
        value_passages: ``(start, end)`` of the passage after each value label, in page order.
    """

    page: PageText
    lines: tuple[Line, ...]
    first_article: int | None
    dates: tuple[Found, ...]
    amounts: tuple[AmountFound, ...]
    words: tuple[AmountFound, ...]
    tax_codes: tuple[Found, ...]
    parties: tuple[PartyBlock, ...]
    value_passages: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class ContractContext:
    """The finds of a whole contract: its source and its pages, in order."""

    source: RecordSource
    pages: tuple[PageFinds, ...]

    def first(self) -> PageFinds | None:
        """The first page, or None for a document without pages."""
        return self.pages[0] if self.pages else None


def _first_article(lines: Sequence[Line]) -> int | None:
    for line in lines:
        if ARTICLE_RE.match(fold(line.text.strip())):
            return line.start
    return None


def _page_finds(page: PageText) -> PageFinds:
    lines = page_lines_at(page)
    hits = tuple(after_label(page, VALUE_LABELS))  # once: the amounts and the value rule use it
    return PageFinds(
        page=page,
        lines=lines,
        first_article=_first_article(lines),
        dates=find_dates(page),
        amounts=find_amounts(page, VALUE_LABELS, hits=hits),
        words=find_amount_in_words(page),
        tax_codes=find_tax_codes(page),
        parties=find_parties(page),
        value_passages=tuple((hit.span.start, hit.span.end) for hit in hits),
    )


def build_context(doc: DocumentText) -> ContractContext:
    """The finds of every page of ``doc``, computed once."""
    return ContractContext(
        source=doc.source,
        pages=tuple(_page_finds(page) for page in doc.pages),
    )


def line_at(lines: Iterable[Line], offset: int) -> Line | None:
    """The line that holds ``offset`` of the page text, or None."""
    for line in lines:
        if line.start <= offset < line.end:
            return line
    return None


def folded_before(page: PageText, line: Line, offset: int) -> str:
    """The folded text of ``line`` from its start up to ``offset`` (same length as the original)."""
    return fold(page.text[line.start : offset])


def has_word(folded: str, words: Iterable[str]) -> bool:
    """True when one of ``words`` (accents or not) stands as a whole word in ``folded``."""
    for word in words:
        pattern = r"(?<!\w)" + re.escape(fold(word)) + r"(?!\w)"
        if re.search(pattern, folded) is not None:
            return True
    return False


# The subject of the contract: the lines of its opening, before the first article, that name a
# kind of contract or an appendix ("Hợp đồng gia công", the title). A line that refers to another
# paper ("Căn cứ hợp đồng ... số ...", "theo hợp đồng ...") is not the subject. First page only.
SUBJECT_SEARCH_LINES: Final = 40
_SUBJECT_KINDS: Final = ("hợp đồng", "contract", "agreement", "phụ lục", "appendix")
_REFERENCE_RE: Final = re.compile(
    r"^can cu (?:hop dong|contract|agreement|phu luc)\b"
    r"|\btheo (?:hop dong|contract|agreement|phu luc)\b"
)


def contract_subject(ctx: ContractContext) -> str:
    """The folded opening of the contract: its lines before the first article that name a kind of
    contract, as whole words, and do not refer to another paper; joined. "" when none."""
    first = ctx.first()
    if first is None:
        return ""
    kept: list[str] = []
    for line in first.lines[:SUBJECT_SEARCH_LINES]:
        folded = fold(line.text.strip())
        if ARTICLE_RE.match(folded) is not None:
            break
        if _REFERENCE_RE.search(folded) is None and has_word(folded, _SUBJECT_KINDS):
            kept.append(folded)
    return " ".join(kept)


def names_term_not_in_subject(folded: str, ctx: ContractContext) -> bool:
    """True when a term's words are to check against the subject of the contract:

    - they name an object or a service (see ``TERM_OBJECT_WORDS``) that the subject does not name;
    - they name a probation ("thử việc") and the subject is an employment contract, where a
      probation is a part of the contract and not its term.

    The subject is read only when the words name one of these."""
    objects = [word for word in TERM_OBJECT_WORDS if has_word(folded, [word])]
    probation = has_word(folded, ["thử việc"])
    if not (objects or probation):
        return False
    subject = contract_subject(ctx)
    if any(not has_word(subject, [word]) for word in objects):
        return True
    return probation and has_word(subject, ["lao động"])


def names_appendix_not_in_subject(folded: str, ctx: ContractContext) -> bool:
    """True when a period's words name an appendix ("Phụ lục có hiệu lực từ ngày ...") and the
    subject of the contract is not an appendix: such a date is to check."""
    if not has_word(folded, ["phụ lục"]):
        return False
    return not has_word(contract_subject(ctx), ["phụ lục", "appendix"])
