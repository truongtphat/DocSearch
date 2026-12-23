"""Lines of a party block (M15-T05): labels, role headings and plausible names.

A label line ("Địa chỉ: ...", "Người đại diện: ...", or a few words and a colon) is never a name.
A plausible name starts with a word for an organisation or a person, is all capitals, or has a
capital at the start of each of its first words, so that a sentence of an article is no name.
Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import Line, strip_span
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.titles import APPENDIX_KIND, CONTRACT_KIND, ENGLISH_PARTY, OTHER_KINDS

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
_HEADING_RE: Final = re.compile(
    r"(?P<lead>dai dien\s+)?(?P<role>(?:ben|nguoi(?!\s+(?:dai dien|lien he|ky)\b))"
    r"(?:\s+[a-z0-9]+){1,4}"
    r"(?:\s*\((?:ben|nguoi)[^()]{1,40}\))?)\s*(?=:|\(|$)"
)
# English headings of a party: "The Seller:", "Party A:".
_ENGLISH_HEADING_RE: Final = re.compile(rf"(?P<role>{ENGLISH_PARTY})\s*(?=:|\(|$)")
# A role heading with a letter and a description: "Bên A (Bên giao thầu)" is "Bên giao thầu".
_LETTER_THEN_ROLE_RE: Final = re.compile(
    r"(?:bên|người)\s+[^\s()]{1,3}\s*\(((?:bên|người)[^()]{1,40})\)$", re.IGNORECASE
)
_ROLE_WORD_RE: Final = re.compile(r"(?<!\w)(?:ben|nguoi)(?!\w)")
# The role of "(sau đây gọi là "Bên B")": quotes around the role are not part of it.
_QUOTES: Final = "\"“”'"
GIVEN_ROLE_RE: Final = re.compile(
    rf"[(,]?\s*(?:sau day goi la|goi tat la|goi la)\s+[{_QUOTES}]?"
    rf"(?P<role>(?:ben|nguoi)[^()\"“”]{{0,30}}?)[{_QUOTES}]?"
    r"\s*\)?\s*[.;]?\s*$"
)
_NEXT_FIELD_RE: Final = re.compile(
    r"[.,;]\s*(?:dia chi|dai dien|chuc vu|ma so thue|dien thoai|tai khoan|tru so|email|fax)(?!\w)"
)
_TRAILING_NAME_CHARS: Final = " ,;:."
# A few words and a colon: a label the rules do not know ("Số CCCD: ...").
_ANY_LABEL_RE: Final = re.compile(r"[^\W\d_][^:]{0,40}:")
_ANY_LABEL_WORDS: Final = 5
# Labels whose value is the name itself.
_NAME_LABEL_RE: Final = re.compile(
    r"(?:ten(?:\s+[a-z]+){0,4}|name|don vi|ho va ten|ho ten|ong\s*[/(]\s*ba\s*\)?|ong|ba)\s*:\s*"
)
# A representative after "Đại diện bên A:" is a person, not the party.
_PERSON_RE: Final = re.compile(r"\s*:?\s*(?:ong|ba)(?!\w)")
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
class Heading:
    role: str
    start: int  # absolute offset of the role
    rest: int  # absolute offset of the text after the ":" (the line end when there is none)


@dataclass(frozen=True, slots=True)
class Name:
    text: str
    role: str | None  # the role given in "(sau đây gọi là ...)", if any
    start: int
    end: int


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
    if starts_with_any(text, _NAME_STARTS):
        return True
    if starts_with_any(text, CONTRACT_KIND + APPENDIX_KIND + OTHER_KINDS):
        return False
    words = text.split()
    if len(words) < 2:
        return False
    return is_caps(text) or all(word[0].isupper() for word in words[:_NAME_HEAD_WORDS])


def is_name_line(line: Line) -> bool:
    """A line that may hold a name: letters, not a label, not a role heading."""
    return _has_letter(line.text) and not is_label(line) and role_heading(line) is None


def _after_colon(text: str, pos: int) -> int:
    """Offset after the ":" that follows a role, with white space; the end when there is none."""
    j = pos
    while j < len(text) and text[j].isspace():
        j += 1
    if j >= len(text) or text[j] != ":":
        return len(text)
    j += 1
    while j < len(text) and text[j].isspace():
        j += 1
    return j


def _heading_match(folded: str) -> re.Match[str] | None:
    return _HEADING_RE.match(folded) or _ENGLISH_HEADING_RE.match(folded)


def _described(role: str) -> str:
    """The descriptive role of "Bên A (Bên giao thầu)"; any other role is kept as written."""
    described = _LETTER_THEN_ROLE_RE.match(role)
    return role if described is None else described.group(1).strip()


def role_heading(line: Line) -> Heading | None:
    """The role heading at the start of a line (numbering removed), or None.

    The role is the descriptive one: "BÊN A (BÊN GIAO HÀNG)" is "BÊN GIAO HÀNG". A role with a
    letter only ("Bên A:") stays as written.
    """
    folded = fold(line.text)
    match = _heading_match(folded)
    if match is None:
        return None
    lead = match.groupdict().get("lead")
    if lead is not None and _PERSON_RE.match(folded, match.end("role")) is not None:
        return None
    role = _described(line.text[match.start("role") : match.end("role")].rstrip())
    if len(_ROLE_WORD_RE.findall(fold(role.split("(")[0]))) > 1:
        return None
    rest = _after_colon(line.text, match.end("role"))
    return Heading(role, line.start, line.start + rest)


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


def read_name(page: PageText, start: int, end: int) -> Name | None:
    """The name in ``[start, end)``: no trailing role text, no trailing punctuation, no label."""
    cut, role = given_role(page, start, end)
    cut = _next_field_cut(page, start, cut)
    begin, stop = strip_span(page.text, start, cut)
    if page.text[begin:stop].startswith(":"):  # a table cell: the label is on the line above
        begin, stop = strip_span(page.text, begin + 1, stop)
    label = _NAME_LABEL_RE.match(fold(page.text[begin:stop]))
    if label is not None:
        begin += label.end()
    while stop > begin and page.text[stop - 1] in _TRAILING_NAME_CHARS:
        stop -= 1
    begin, stop = strip_span(page.text, begin, stop)
    if begin >= stop or not _has_letter(page.text[begin:stop]):
        return None
    if starts_with_any(page.text[begin:stop], PARTY_LABEL_LINES):
        return None
    if not is_plausible_name(" ".join(page.text[begin:stop].split())):
        return None
    return Name(" ".join(page.text[begin:stop].split()), role, begin, stop)
