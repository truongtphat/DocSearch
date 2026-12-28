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
from docsearch.fields.matching import contains_words, fold, starts_with_any
from docsearch.fields.role_words import ROLE_WORDS
from docsearch.fields.titles import (
    AGREEMENT_KIND,
    ARTICLE_RE,
    ENGLISH_PARTY,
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
# Signing phrases: "today", "signed", "made at", "made on" (Vietnamese, without accents).
SIGNING_PHRASES: Final = ("hom nay", "ky ket", "lap tai", "made on", "signed on")
# A party line: an optional number, a role at the start, the name before a colon or a bracket
# (folded). English party headings: see ``ENGLISH_PARTY``.
_ROLE_WORD_ALT: Final = "|".join(re.escape(fold(word)) for word in ROLE_WORDS)
PARTY_LABEL_RE: Final = re.compile(
    r"^(?:\d{1,2}[.)]\s*|[ivx]{1,4}[.)]\s*)?"
    rf"(?:(?:ben|nguoi)\b[^:(]{{0,60}}|(?:{_ROLE_WORD_ALT})\b[^:(]{{0,60}}|{ENGLISH_PARTY}\s*)[:(]"
)
# A capitals line that is only a role heading, with no colon: "I. BÊN THUÊ DỊCH VỤ".
PARTY_HEADING_ONLY_RE: Final = re.compile(
    r"^(?:\d{1,2}[.)]\s*|[ivx]{1,4}[.)]\s*)?(?:ben|nguoi)\b[^:(]{0,60}$"
)
# The letter labels "Bên A" and "Bên B" of a two-party contract.
BEN_A_RE: Final = re.compile(r"\bben a\b")
BEN_B_RE: Final = re.compile(r"\bben b\b")
# Only the first pages are read for signs.
SIGN_PAGES: Final = 2
CONTRACT_SIGNS_NEEDED: Final = 2
APPENDIX_SIGNS_NEEDED: Final = 1
PARTY_SIGN: Final = "party"
_DIGIT_RE: Final = re.compile(r"\d")
# A number label of a contract, other than "Số": "Mã hợp đồng:", "Contract No." (M15-T44).
_NUMBER_SIGN_RE: Final = re.compile(r"(?:ma (?:so )?(?:hop dong|ho so)|contract no)(?!\w)")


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


def _party_label(raw: str, folded: str) -> str | None:
    """The label of a party line: a role with a colon or bracket, or a line in capitals that is
    only the role heading ("I. BÊN THUÊ DỊCH VỤ")."""
    match = PARTY_LABEL_RE.match(folded)
    if match is not None:
        return match.group(0).rstrip("(: ")
    if raw == raw.upper() and PARTY_HEADING_ONLY_RE.match(folded) is not None:
        return folded
    return None


def _line_signs(raw: str, folded: str) -> set[str]:
    signs: set[str] = set()
    if ARTICLE_RE.match(folded):
        signs.add("article")
    if NUMBER_LABEL_RE.match(folded) or (
        _DIGIT_RE.search(raw)
        and (contains_words(raw, "hop dong so") or _NUMBER_SIGN_RE.match(folded))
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
            label = _party_label(raw, folded)
            if label is not None:
                labels.add(label)
            text_parts.append(folded)
    joined = "\n".join(text_parts)
    if len(labels) >= 2 or (BEN_A_RE.search(joined) and BEN_B_RE.search(joined)):
        signs.add(PARTY_SIGN)
    return signs


def _is_agreement(page: PageText) -> bool:
    """True when the title on the page is "Thỏa thuận ...": a contract only with two parties."""
    head = find_title(page)
    return head is not None and starts_with_any(head.folded, AGREEMENT_KIND)


def _enough_signs(page: PageText, kind: _Title, signs: set[str]) -> bool:
    if kind is _Title.APPENDIX:
        return len(signs) >= APPENDIX_SIGNS_NEEDED
    if _is_agreement(page):
        return PARTY_SIGN in signs and len(signs) >= CONTRACT_SIGNS_NEEDED
    return len(signs) >= CONTRACT_SIGNS_NEEDED


def is_contract(doc: DocumentText) -> bool:
    """True when the title names a contract and the first pages carry enough signs.

    A document without pages, or without a title, is not a contract. A "Thỏa thuận" title needs
    the two parties as well as one more sign.
    """
    if not doc.pages:
        return False
    kind = _title_kind(doc.pages[0])
    if kind is None:
        return False
    signs = _document_signs(doc.pages[:SIGN_PAGES])
    return _enough_signs(doc.pages[0], kind, signs)
