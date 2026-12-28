"""Lines of a party block (M15-T05): labels, role headings and plausible names.

A label line ("Địa chỉ: ...", "Người đại diện: ...", or a few words and a colon) is never a name.
A name ends before its representative and before the next field; its doubts are its own (M15-T38).
The role headings are in ``party_headings`` (M15-T39), re-exported here.
A plausible name starts with a word for an organisation or a person, is all capitals, or has a
capital at the start of each of its first words, so that a sentence of an article is no name.
Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import NAME_CUT, Line, strip_span
from docsearch.fields.finders.party_headings import Heading, role_heading
from docsearch.fields.finders.party_name_end import (
    Representative,
    find_representative,
    has_inner_mark,
)
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.role_words import NAME_STRONG_STARTS
from docsearch.fields.titles import APPENDIX_KIND, CONTRACT_KIND, OTHER_KINDS

__all__ = ["Heading", "role_heading"]  # re-exported: the rules moved to party_headings (M15-T39)

PARTY_LABEL_LINES: Final[tuple[str, ...]] = (
    "địa chỉ",
    "trụ sở",
    "đại diện",
    "chức vụ",
    "mã số thuế",
    "điện thoại",
    "tài khoản",
    "email",
    "fax",
    "giấy",
    "người đại diện",
    "người liên hệ",
    "người ký",
)
KEY_LABEL_LINES: Final[tuple[str, ...]] = ("địa chỉ", "trụ sở", "mã số thuế", "đại diện")
_NUMBERING_RE: Final = re.compile(r"\s*(?:[-•*\u2013]|\d{1,2}[.)]|[IVXivx]{1,4}[.)])\s+")
# The role of "(sau đây gọi là "Bên B")": quotes around the role are not part of it.
_QUOTES: Final = "\"“”'"
GIVEN_ROLE_RE: Final = re.compile(
    rf"[(,]?\s*(?:sau day goi la|goi tat la|goi la)\s+[{_QUOTES}]?"
    rf"(?P<role>(?:ben|nguoi)[^()\"“”]{{0,30}}?)[{_QUOTES}]?"
    r"\s*\)?\s*[.;]?\s*$"
)
_NEXT_FIELD_RE: Final = re.compile(
    r"[.,;]\s*(?:dia chi|dai dien|chuc vu|ma so thue|mst|tax\s+code|dien thoai|tai khoan|tru so"
    r"|email|fax)(?!\w)|[.,;]\s*tax\s*$"  # "tax" at the line end: "code" is on the next line
)
_TRAILING_NAME_CHARS: Final = " ,;:.-\u2013"  # a dash before a cut is no part of the name
# A full stop after a legal ending is part of the name: "Sample Harbor Ltd." (M15-T44).
_LEGAL_END_DOT_RE: Final = re.compile(r"\b(?:ltd|inc|llc|jsc|corp)\.$", re.IGNORECASE)
# The start of an address (folded): a district, a ward, a commune, a town, a number, a street.
_ADDRESS_START_RE: Final = re.compile(
    r"(?:huyen|quan|phuong|xa|thi tran|thi xa|thanh pho|tinh)(?!\w)|so\s+\d|duong(?!\w)"
)
# A few words and a colon: a label the rules do not know ("Số CCCD: ...").
_ANY_LABEL_RE: Final = re.compile(r"[^\W\d_][^:]{0,40}:")
_ANY_LABEL_WORDS: Final = 5
# Labels whose value is the name itself.
_NAME_LABEL_RE: Final = re.compile(
    r"(?:ten(?:\s+[a-z]+){0,4}|name|don vi|ho va ten|ho ten|ong\s*[/(]\s*ba\s*\)?|ong|ba)\s*:\s*"
)
# First words of an organisation or of a person with a title.
_NAME_STARTS: Final[tuple[str, ...]] = (
    "công ty",
    "tổng công ty",
    "tập đoàn",
    "ngân hàng",
    "doanh nghiệp",
    "hợp tác xã",
    "chi nhánh",
    "trung tâm",
    "văn phòng",
    "trường",
    "bệnh viện",
    "viện",
    "ban quản lý",
    "ủy ban",
    "hộ kinh doanh",
    "ông",
    "bà",
)
_MAX_NAME_CHARS: Final = 150
_NAME_HEAD_WORDS: Final = 4


@dataclass(frozen=True, slots=True)
class Name:
    text: str
    role: str | None  # the role given in "(sau đây gọi là ...)", if any
    start: int
    end: int
    doubts: tuple[str, ...] = ()  # doubts of the name only: the role is not lowered by them
    cut: bool = False  # a representative was cut off after the name: it is never joined


# The start of an address or bank line whose value may wrap onto the next line (M15-T39).
WRAP_LABELS: Final[tuple[str, ...]] = (
    "địa chỉ",
    "trụ sở",
    "tài khoản",
    "số tài khoản",
    "tại ngân hàng",
)


def wraps_label_line(above: Line, name_line: Line) -> bool:
    """True when ``name_line`` is the wrapped end of the address or bank line ``above``.

    All of these must hold: ``above`` starts with an address or account label and has a value
    after its colon; it does not end with "." or ";"; ``name_line`` does not start with a strong
    word of an organisation; and it is not in capitals below a line that is not in capitals.
    """
    _label, colon, value = above.text.partition(":")
    if not starts_with_any(above.text, WRAP_LABELS) or not colon or not value.strip():
        return False
    if above.text.rstrip().endswith((".", ";")):
        return False
    if starts_with_any(name_line.text, NAME_STRONG_STARTS):
        return False
    return not (is_caps(name_line.text) and not is_caps(above.text))


def strip_numbering(line: Line) -> Line:
    """The line without its numbering or bullet ("1. ", "I. ", "- ")."""
    match = _NUMBERING_RE.match(line.text)
    lead = match.end() if match else len(line.text) - len(line.text.lstrip())
    return Line(line.start + lead, line.text[lead:])


def is_caps(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters)


def _has_letter(text: str) -> bool:
    return any(ch.isalpha() for ch in text)


def is_label(line: Line) -> bool:
    """True for a known label, or a few words and a colon that are no role and no name label."""
    if role_heading(line) is not None:
        return False
    if starts_with_any(line.text, PARTY_LABEL_LINES):
        return True
    folded = fold(line.text)
    match = _ANY_LABEL_RE.match(folded)
    if match is None or _NAME_LABEL_RE.match(folded) is not None:
        return False
    return len(match.group().split()) <= _ANY_LABEL_WORDS


def is_plausible_name(text: str) -> bool:
    """True for an organisation or a person: see the module text. Never true with a colon."""
    if ":" in text or len(text) > _MAX_NAME_CHARS:
        return False
    words = text.split()
    if len(words) < 2:  # one word is no name: "diện" is a wrapped "đại diện", not "viện"
        return False
    if starts_with_any(text, _NAME_STARTS):
        return True
    if starts_with_any(text, CONTRACT_KIND + APPENDIX_KIND + OTHER_KINDS):
        return False
    return is_caps(text) or all(word[0].isupper() for word in words[:_NAME_HEAD_WORDS])


def is_name_line(line: Line) -> bool:
    """A line that may hold a name: letters, not a label, not a role heading."""
    return _has_letter(line.text) and not is_label(line) and role_heading(line) is None


def _next_field_cut(page: PageText, start: int, end: int) -> int:
    """Where another field (such as "Mã số thuế") starts after the name, or ``end``."""
    match = _NEXT_FIELD_RE.search(fold(page.text[start:end]))
    return end if match is None else start + match.start()


def given_role(page: PageText, start: int, end: int) -> tuple[int, str | None]:
    """Where a trailing "(sau đây gọi là Bên A)" starts in ``[start, end)``, and its role."""
    match = GIVEN_ROLE_RE.search(fold(page.text[start:end]))
    if match is None:
        return end, None
    role = page.text[start + match.start("role") : start + match.end("role")]
    return start + match.start(), role


def role_bracket_open(match: re.Match[str]) -> bool:
    """True when a bracket or a quote before the role of a ``GIVEN_ROLE_RE`` match is still open
    at the end of the match, so that the role may go on onto the next line (M15-T41)."""
    head = match.group()
    tail = match.string[match.end("role") : match.end()]
    opened = "(" in head or any(quote in head for quote in _QUOTES)
    return opened and not any(ch in ")" + _QUOTES for ch in tail)


def _name_cut(page: PageText, start: int, cut: int) -> tuple[int, Representative | None]:
    """Where the name ends in ``[start, cut)``: the earliest of a representative and a field.

    The representative is returned only when it is the cut (M15-T38).
    """
    rep = find_representative(page.text, start, cut)
    stop = _next_field_cut(page, start, cut if rep is None else rep.offset)
    return stop, (rep if rep is not None and stop == rep.offset else None)


def _ends_with_legal_dot(text: str) -> bool:
    return text.endswith(".") and _LEGAL_END_DOT_RE.search(fold(text)) is not None


def read_name(page: PageText, start: int, end: int) -> Name | None:
    """The name in ``[start, end)``: no trailing role text, representative, punctuation or label.

    The name is ``cut`` when a representative follows it; a cut with the doubt ``name_cut``, or a
    comma, semicolon or slash left inside the name, gives that doubt.
    """
    cut, role = given_role(page, start, end)
    cut, rep = _name_cut(page, start, cut)
    begin, stop = strip_span(page.text, start, cut)
    if page.text[begin:stop].startswith(":"):  # a table cell: the label is on the line above
        begin, stop = strip_span(page.text, begin + 1, stop)
    label = _NAME_LABEL_RE.match(fold(page.text[begin:stop]))
    if label is not None:
        begin += label.end()
    while stop > begin and page.text[stop - 1] in _TRAILING_NAME_CHARS:
        if _ends_with_legal_dot(page.text[begin:stop]):
            break
        stop -= 1
    begin, stop = strip_span(page.text, begin, stop)
    if begin >= stop or not _has_letter(page.text[begin:stop]):
        return None
    if starts_with_any(page.text[begin:stop], PARTY_LABEL_LINES):
        return None
    name_text = " ".join(page.text[begin:stop].split())
    if not is_plausible_name(name_text) or _ADDRESS_START_RE.match(fold(name_text)) is not None:
        return None  # an address part ("Huyện Mẫu, ...") is never a name (M15-T44)
    doubtful = rep is not None and not rep.sure
    # a text with an open bracket is cut (M15-T44): the name may go on after the bracket
    open_bracket = name_text.count("(") > name_text.count(")")
    doubts = (NAME_CUT,) if doubtful or open_bracket or has_inner_mark(name_text) else ()
    return Name(name_text, role, begin, stop, doubts=doubts, cut=rep is not None)
