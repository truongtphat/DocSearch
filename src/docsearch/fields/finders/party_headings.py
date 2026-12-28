"""Role headings of a party (M15-T05, moved from ``party_lines`` in M15-T39).

A role heading starts a line: "Bên A:", "Người mua:", "Party A:", "Đại diện bên A:". The role is
the descriptive one when the heading gives it in brackets ("Bên A (Bên giao thầu)"). A bidder or
investor heading ("Nhà thầu (Bên bán):", "Chủ đầu tư (Bên A):") is read after the two others
(M15-T39). A role written as one word before a colon ("Bênbán:") is read with the doubt
``role_joined`` (M15-T40). Pure, no I/O.
Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.finders.base import ROLE_JOINED, Line
from docsearch.fields.matching import fold
from docsearch.fields.titles import ENGLISH_PARTY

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
# A representative after "Đại diện bên A:" is a person, not the party.
_PERSON_RE: Final = re.compile(r"\s*:?\s*(?:ong|ba)(?!\w)")
# Bidder and investor headings (M15-T39): "Nhà thầu (Bên bán): ...", "Chủ đầu tư (Bên A): ...".
# The words are written with accents and folded once; the bracket and then ":" or the line end.
_BIDDER_ROLES: Final[tuple[str, ...]] = (
    "nhà thầu",
    "chủ đầu tư",
    "bên mời thầu",
    "nhà cung cấp",
    "đơn vị cung cấp",
    "khách hàng",
)
# The bracket holds a role only: "(Bên bán)", "(sau đây gọi là Bên A)", "(gọi tắt là "Bên A")".
# A signature bracket ("(ký, ghi rõ họ tên)") is no role. The inner role is the group "inner".
_BRACKET_ROLE: Final = (
    r"\(\s*(?:(?:sau day goi tat la|sau day goi la|goi tat la|goi la)\s+)?"
    r"[\"'\u201c\u201d]?(?P<inner>(?:ben|nguoi)\s+[^()\"'\u201c\u201d]{1,40}?)"
    r"[\"'\u201c\u201d]?\s*\)"
)
_BIDDER_HEADING_RE: Final = re.compile(
    r"(?P<role>"
    + "|".join(fold(word) for word in _BIDDER_ROLES)
    + r")\s*"
    + _BRACKET_ROLE
    + r"\s*(?=:|$)"
)
# A role written as one word before a colon, from the closed list (M15-T40): "Bênbán  :".
# The folded word maps to the role as written: "ban" to "bán", "A" and "B" stay letters.
_JOINED_HEADING_RE: Final = re.compile(
    r"ben(?P<word>ban|mua|cho\s?thue|thue|giao|nhan|a|b)(?=\s*:)"
)
_JOINED_ROLE_WORDS: Final[dict[str, str]] = {
    "ban": "bán",
    "mua": "mua",
    "chothue": "cho thuê",
    "thue": "thuê",
    "giao": "giao",
    "nhan": "nhận",
    "a": "A",
    "b": "B",
}
# A descriptive role in the bracket: "Bên bán" is one; "Bên A" (a letter) is not.
_DESCRIBED_INNER_RE: Final = re.compile(r"\s*(?:ben|nguoi)\s+\S{2,}")
_LETTER_INNER_RE: Final = re.compile(r"\s*(?:ben|nguoi)\s+([a-z0-9])\s*")


@dataclass(frozen=True, slots=True)
class Heading:
    role: str
    start: int  # absolute offset of the role
    rest: int  # absolute offset of the text after the ":" (the line end when there is none)
    doubts: tuple[str, ...] = ()  # the role is read from a heading that is not as usual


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


def _bidder_heading(line: Line, folded: str) -> Heading | None:
    """The role of a bidder or investor heading: the descriptive role in the bracket, else the
    word before it ("Nhà thầu (Bên A):" is "Nhà thầu"). The name may follow the ":" (M15-T39)."""
    match = _BIDDER_HEADING_RE.match(folded)
    if match is None:
        return None
    inner_start, inner_end = match.span("inner")
    if _DESCRIBED_INNER_RE.match(folded, inner_start, inner_end) is not None:
        role = line.text[inner_start:inner_end].strip()
    else:
        role = line.text[match.start("role") : match.end("role")]
    rest = _after_colon(line.text, match.end())
    return Heading(role, line.start, line.start + rest)


def bidder_letter(text: str) -> str:
    """The letter of a bidder heading such as "Chủ đầu tư (Bên A)"; "" when there is none."""
    folded = fold(text)
    match = _BIDDER_HEADING_RE.match(folded)
    if match is None:
        return ""
    letter = _LETTER_INNER_RE.fullmatch(folded, *match.span("inner"))
    return "" if letter is None else letter.group(1)


def _joined_heading(line: Line, folded: str) -> Heading | None:
    """A role written as one word and a colon: "Bênbán  : X" is the role "Bên bán", with a doubt."""
    match = _JOINED_HEADING_RE.match(folded)
    if match is None:
        return None
    word = _JOINED_ROLE_WORDS[re.sub(r"\s", "", match.group("word"))]
    rest = _after_colon(line.text, match.end())
    return Heading(f"Bên {word}", line.start, line.start + rest, (ROLE_JOINED,))


def role_heading(line: Line) -> Heading | None:
    """The role heading at the start of a line (numbering removed), or None.

    The role is the descriptive one: "BÊN A (BÊN GIAO HÀNG)" is "BÊN GIAO HÀNG". A role with a
    letter only ("Bên A:") stays as written.
    """
    folded = fold(line.text)
    match = _heading_match(folded)
    if match is None:
        return _joined_heading(line, folded) or _bidder_heading(line, folded)
    lead = match.groupdict().get("lead")
    if lead is not None and _PERSON_RE.match(folded, match.end("role")) is not None:
        return None
    role = _described(line.text[match.start("role") : match.end("role")].rstrip())
    if len(_ROLE_WORD_RE.findall(fold(role.split("(")[0]))) > 1:
        return None
    rest = _after_colon(line.text, match.end("role"))
    return Heading(role, line.start, line.start + rest)
