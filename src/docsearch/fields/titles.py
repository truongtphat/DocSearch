"""Title search at the top of page 1 for the document readers (M15-T04). Pure, no I/O.

The title is the first line, among the first 40 non-blank lines, that starts with a document-kind
phrase (contract, appendix or another common kind) and looks like a title. Lines that are neither
are skipped, not a stop: scan specks, page numbers, national header and letterhead, contact,
number and date lines, bracketed references. The search stops only at the body: a party line, a
line starting "căn cứ" or "hôm nay", or an article heading. A title whose first part is another
kind is never a contract, in either language order. Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, StrEnum
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.matching import fold, starts_with_any, tokens, word_hits

# Lines examined for the title, counted over non-blank lines (scan noise and letterheads use some).
TITLE_SCAN_LINES: Final = 40
# A line that is not all capitals is still a title when it is at most this many words long.
SHORT_LINE_WORDS: Final = 12
CAPITALS_RATIO: Final = 0.8
# A line that opens with a bracket is a reference such as "(Thực hiện theo hợp đồng ...)".
BRACKETS: Final = ("(", "[")

# Document kinds, folded. The first word of a title names its kind.
# Contracts, in Vietnamese and in English (bilingual contracts are in scope).
CONTRACT_KIND: Final = ("hop dong", "contract", "agreement", "thoa thuan")
# "Thỏa thuận" is a contract only with two parties and one more sign (see ``doc_type``).
AGREEMENT_KIND: Final = ("thoa thuan",)
# An English-only title ends with its kind: "DISTRIBUTION CONTRACT", "CONFIDENTIALITY AGREEMENT".
# With one of these words before the kind it is a paper about one ("TERMINATION OF CONTRACT").
ENGLISH_ABOUT_RE: Final = re.compile(r"\b(?:of|to|for|on|under|from|with|the|this|draft)\b")
ENGLISH_KIND_END_RE: Final = re.compile(r"\b(?:contract|agreement)$")
# An appendix ("phụ lục"): a contract only when its title or the lines after it refer to one.
APPENDIX_KIND: Final = ("phu luc",)
# Other common kinds of paper that are about a contract or only mention one. A title that starts
# with one of these is never a contract. Each has a reason: they are paper kinds met in practice.
OTHER_KINDS: Final = (
    "bien ban",  # minutes (acceptance, liquidation)
    "de nghi",  # request, e.g. a payment request
    "giay de nghi",  # request slip
    "quyet dinh",  # decision
    "cong van",  # official letter
    "thong bao",  # notice
    "to trinh",  # proposal memo
    "bao gia",  # quotation
    "bao cao",  # report
    "giay uy quyen",  # power of attorney
    "bao lanh",  # guarantee letter (bảo lãnh): a bank's promise, it names a contract only
    "thu bao lanh",  # guarantee letter, with the word "thư" (letter)
    "chung thu bao lanh",  # guarantee certificate (chứng thư bảo lãnh)
    "hoa don",  # invoice
    "phieu",  # slip or form
    "minutes",  # English minutes
    "request",  # English request
    "quotation",  # English quotation
    "invoice",  # English invoice
    "letter",  # English letter
    "notice",  # English notice
    "decision",  # English decision
    "report",  # English report
)
# The body starts: a sentence of the preamble or a signing line ends the search.
BODY_START: Final = ("can cu", "hom nay")
# The national header (both lines, folded) and the company and contact lines of a letterhead.
NATIONAL_HEADER: Final = ("cong hoa xa hoi chu nghia viet nam", "doc lap tu do hanh phuc")
LETTERHEAD_START: Final = ("cong ty", "cty", "tnhh", "co phan", "doanh nghiep", "chi nhanh")
CONTACT_START: Final = (
    "dia chi",
    "dien thoai",
    "tel",
    "fax",
    "email",
    "website",
    "ma so thue",
    "mst",
)
# A party line: a role word at the start ("Bên", "Người").
PARTY_START: Final = ("ben", "nguoi")
# English party headings, as a pattern on folded text: "The Seller", "The Service Provider",
# "Party A". The usual roles of the common kinds of contract.
ENGLISH_PARTY: Final = (
    r"(?:the (?:seller|buyer|purchaser|supplier|customer|client|(?:service )?provider"
    r"|(?:sub)?contractor|consultant|agent|principal|distributor|manufacturer|lessor|lessee"
    r"|landlord|tenant|employer|employee|lender|borrower|licensor|licensee|carrier|shipper"
    r"|insurer|insured|disclosing party|receiving party)|party [a-z0-9]{1,2})"
)
ARTICLE_RE: Final = re.compile(r"(?:dieu\s*\d|article\s*\d)")
NUMBER_LABEL_RE: Final = re.compile(r"^so\b\s*(hop dong|hd\S*)?\s*:?\s*\d")
DATE_RE: Final = re.compile(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|ngay \d")
_RULE_RE: Final = re.compile(r"^[\s\-*_=~\u2013\u2014]{3,}$")


class Group(StrEnum):
    """What a title is about: a contract, an appendix, or another kind of paper."""

    CONTRACT = "contract"
    APPENDIX = "appendix"
    OTHER = "other"


class _Line(Enum):
    SKIP = "skip"  # noise: ignored by the search
    STOP = "stop"  # the body starts: the search ends
    TEXT = "text"  # an ordinary line: a title candidate


# A licence or registration line of a letterhead: its label, then a number (folded, M15-T44).
_LICENCE_LINE_RE: Final = re.compile(
    r"(?:gpkd|gcn|gcndkkd|dkkd|msdn|giay phep|giay chung nhan|ma so doanh nghiep)(?!\w)"
    r"[^\d]{0,60}\d"
)


@dataclass(frozen=True, slots=True)
class TitleHead:
    """The title that the search found.

    Attributes:
        position: Index of the title among the non-blank lines of the page.
        raw: The title line as written, stripped (NFC).
        folded: The title line folded for matching.
        group: What the title is about.
        above: The unknown all-capital line directly above the title, or None.
    """

    position: int
    raw: str
    folded: str
    group: Group
    above: str | None


def page_lines(page: PageText) -> tuple[str, ...]:
    """The non-blank lines of the page, stripped, in order."""
    return tuple(line.strip() for line in page.text.splitlines() if line.strip())


def is_bilingual_pair(first: str, second: str) -> bool:
    """True when one line is Vietnamese (has a letter outside ASCII) and the other is English."""
    return (_is_vietnamese(first) and _is_english(second)) or (
        _is_english(first) and _is_vietnamese(second)
    )


def _is_vietnamese(text: str) -> bool:
    return any(ord(ch) > 127 and ch.isalpha() for ch in text)


def _is_english(text: str) -> bool:
    return any(ch.isalpha() for ch in text) and not _is_vietnamese(text)


def _letters(raw: str) -> list[str]:
    return [ch for ch in raw if ch.isalpha()]


def _is_capitals(raw: str) -> bool:
    letters = _letters(raw)
    if len(letters) < 2:
        return False
    return sum(1 for ch in letters if ch.isupper()) >= CAPITALS_RATIO * len(letters)


def _looks_like_title(raw: str) -> bool:
    """Mostly capitals, or a short line that does not end a sentence with "." or ","."""
    if raw.rstrip().endswith((".", ",")):
        return False
    if _is_capitals(raw):
        return True
    return len(_letters(raw)) >= 2 and len(raw.split()) <= SHORT_LINE_WORDS


def _is_rule(raw: str) -> bool:
    return _RULE_RE.fullmatch(raw) is not None


def _is_header(folded: str) -> bool:
    """At least half of the words of one national-header phrase occur in the line."""
    return any(word_hits(folded, phrase) * 2 >= len(tokens(phrase)) for phrase in NATIONAL_HEADER)


def _is_number_or_date(folded: str) -> bool:
    return NUMBER_LABEL_RE.match(folded) is not None or DATE_RE.search(folded) is not None


def _is_skipped(raw: str, folded: str) -> bool:
    """Noise. A line that starts with a kind is a title even when it carries a date or number."""
    return (
        _is_rule(raw)
        or not _letters(raw)
        or raw.startswith(BRACKETS)
        or starts_with_any(folded, CONTACT_START)
        or (_piece_group(raw) is None and (_is_header(folded) or _is_number_or_date(folded)))
    )


def _classify(raw: str) -> _Line:
    folded = fold(raw)
    if _is_skipped(raw, folded):
        return _Line.SKIP
    if starts_with_any(folded, PARTY_START + BODY_START) or ARTICLE_RE.match(folded):
        return _Line.STOP
    return _Line.TEXT


def _english_contract(piece: str, folded: str) -> bool:
    """An English-only line of at least two words that ends with "contract" or "agreement"."""
    return (
        not _is_vietnamese(piece)
        and len(folded.split()) >= 2
        and ENGLISH_ABOUT_RE.search(folded) is None
        and ENGLISH_KIND_END_RE.search(folded) is not None
    )


def _piece_group(piece: str) -> Group | None:
    folded = fold(piece)
    if starts_with_any(folded, CONTRACT_KIND):
        return Group.CONTRACT
    if starts_with_any(folded, APPENDIX_KIND):
        return Group.APPENDIX
    if starts_with_any(folded, OTHER_KINDS):
        return Group.OTHER
    return Group.CONTRACT if _english_contract(piece, folded) else None


def _line_group(raw: str) -> Group | None:
    """The kind of a line. Parts split by "/" count: any other kind among them wins."""
    groups = [group for piece in raw.split("/") if (group := _piece_group(piece)) is not None]
    if Group.OTHER in groups:
        return Group.OTHER
    return groups[0] if groups else None


def _is_licence_line(folded: str) -> bool:
    """A numbered licence or registration line of a letterhead ("GPKD số: 55/GP"): no title."""
    return _LICENCE_LINE_RE.match(folded) is not None


def _above(lines: tuple[str, ...], position: int) -> str | None:
    """The nearest line above the title that is not noise, when it is an all-capital title line
    that is not a letterhead. Such a line may be the first part of another title."""
    for raw in reversed(lines[:position]):
        kind = _classify(raw)
        if kind is _Line.SKIP or _is_licence_line(fold(raw)):
            continue
        is_candidate = kind is _Line.TEXT and _is_capitals(raw) and len(raw.split()) >= 2
        if is_candidate and not starts_with_any(fold(raw), LETTERHEAD_START):
            return raw
        return None
    return None


def find_title(page: PageText) -> TitleHead | None:
    """The title of the page: the first line that starts with a kind and looks like a title.

    Returns None when the search reaches the body before any title, or finds none.
    """
    lines = page_lines(page)[:TITLE_SCAN_LINES]
    for position, raw in enumerate(lines):
        kind = _classify(raw)
        if kind is _Line.STOP:
            return None
        if kind is _Line.SKIP:
            continue
        group = _line_group(raw)
        if group is None or not _looks_like_title(raw):
            continue
        return TitleHead(
            position=position,
            raw=raw,
            folded=fold(raw),
            group=group,
            above=_above(lines, position),
        )
    return None


def title_block(page: PageText) -> tuple[str, ...]:
    """The folded lines of the title: the title and the title-like lines straight after it.

    The block starts at the title found by ``find_title``; a letterhead above it is not part of
    the block. It ends at the first line that is noise, a body line or an ordinary sentence.
    """
    head = find_title(page)
    if head is None:
        return ()
    block = [head.folded]
    for raw in page_lines(page)[head.position + 1 : TITLE_SCAN_LINES]:
        if _classify(raw) is not _Line.TEXT or not _looks_like_title(raw):
            break
        block.append(fold(raw))
    return tuple(block)
