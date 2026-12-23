"""Is this document a contract? (M15-T04, D-114). Page text only, and "no" when in doubt.

Two things must hold. The title found on page 1 (see ``titles.find_title``) is about a contract:
its kind is the contract word, or "phụ lục" with a reference to a contract. And the first two
pages show enough supporting signs: two parties, an article heading, a contract number, a signing
phrase. A contract needs two signs, an appendix one. A title of another kind is never a contract,
and neither is a contract word that directly follows an unknown all-capital line, unless the two
lines are the Vietnamese and English halves of one title. Word lists live in ``titles``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from enum import Enum
from typing import Final

from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.matching import contains_words, fold
from docsearch.fields.titles import (
    ARTICLE_RE,
    NUMBER_LABEL_RE,
    Group,
    find_title,
    is_bilingual_pair,
    page_lines,
)

# Phrases that tie an appendix to its contract: "của hợp đồng" and "hợp đồng số".
REFERENCE_PHRASES: Final = ("cua hop dong", "hop dong so")
# The title and the ten lines after it are searched for a reference.
APPENDIX_WINDOW: Final = 11
# Signing phrases: "today", "signed", "made at" (Vietnamese, without accents).
SIGNING_PHRASES: Final = ("hom nay", "ky ket", "lap tai")
# A party line: a role at the start, the name before a colon or a bracket (folded).
PARTY_LABEL_RE: Final = re.compile(r"^(ben|nguoi)\b[^:(]{0,60}[:(]")
# The letter labels "Bên A" and "Bên B" of a two-party contract.
BEN_A_RE: Final = re.compile(r"\bben a\b")
BEN_B_RE: Final = re.compile(r"\bben b\b")
# Only the first pages are read for signs.
SIGN_PAGES: Final = 2
CONTRACT_SIGNS_NEEDED: Final = 2
APPENDIX_SIGNS_NEEDED: Final = 1
_DIGIT_RE: Final = re.compile(r"\d")


class _Title(Enum):
    CONTRACT = "contract"
    APPENDIX = "appendix"


def _refers_to_contract(page: PageText, position: int) -> bool:
    lines = page_lines(page)[position : position + APPENDIX_WINDOW]
    return any(contains_words(line, phrase) for line in lines for phrase in REFERENCE_PHRASES)


def _title_kind(page: PageText) -> _Title | None:
    """What the title on page 1 is about, or None when it names no contract."""
    head = find_title(page)
    if head is None or head.group is Group.OTHER:
        return None
    if head.above is not None and not is_bilingual_pair(head.above, head.raw):
        return None
    if head.group is Group.APPENDIX:
        return _Title.APPENDIX if _refers_to_contract(page, head.position) else None
    return _Title.CONTRACT


def _party_label(folded: str) -> str | None:
    match = PARTY_LABEL_RE.match(folded)
    return None if match is None else match.group(0).rstrip("(: ")


def _line_signs(raw: str, folded: str) -> set[str]:
    signs: set[str] = set()
    if ARTICLE_RE.match(folded):
        signs.add("article")
    if NUMBER_LABEL_RE.match(folded) or (
        _DIGIT_RE.search(raw) and contains_words(raw, "hop dong so")
    ):
        signs.add("number")
    if any(contains_words(raw, phrase) for phrase in SIGNING_PHRASES):
        signs.add("signing")
    return signs


def _document_signs(pages: Sequence[PageText]) -> set[str]:
    """The kinds of sign found in the pages: party, article, number, signing."""
    signs: set[str] = set()
    labels: set[str] = set()
    text_parts: list[str] = []
    for page in pages:
        for raw in page_lines(page):
            folded = fold(raw)
            signs |= _line_signs(raw, folded)
            label = _party_label(folded)
            if label is not None:
                labels.add(label)
            text_parts.append(folded)
    joined = "\n".join(text_parts)
    if len(labels) >= 2 or (BEN_A_RE.search(joined) and BEN_B_RE.search(joined)):
        signs.add("party")
    return signs


def is_contract(doc: DocumentText) -> bool:
    """True when the title names a contract and the first pages carry enough signs.

    A document without pages, or without a title, is not a contract.
    """
    if not doc.pages:
        return False
    kind = _title_kind(doc.pages[0])
    if kind is None:
        return False
    needed = APPENDIX_SIGNS_NEEDED if kind is _Title.APPENDIX else CONTRACT_SIGNS_NEEDED
    return len(_document_signs(doc.pages[:SIGN_PAGES])) >= needed
