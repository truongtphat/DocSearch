"""Role headings of a party (M15-T05, moved from ``party_lines`` in M15-T39).

A role heading starts a line: "Bên A:", "Người mua:", "Party A:", "Đại diện bên A:". The role is
the descriptive one, without the letter, in every order and with every joint: "Bên A (Bên giao
thầu)", "Bên bán (Bên A)", "Bên A - Bên bán", "Bên A/Bên bán", "Bên A là bên bán" (M15-T44). The
words of the heading are read by ``heading_parts``; a bidder or investor role ("Chủ đầu tư",
"Nhà thầu") is one of ``role_words.ROLE_WORDS`` (M15-T39). A role written as one word before a colon
("Bênbán:") is read with the doubt ``role_joined`` (M15-T40). A heading with a part that is neither
a role nor a letter is read with the doubt ``role_unclear`` (M15-T44). Pure, no I/O.
Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.finders.base import ROLE_JOINED, Line
from docsearch.fields.finders.heading_parts import read_role
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.role_words import NAME_STRONG_STARTS
from docsearch.fields.titles import ENGLISH_PARTY

# A heading that is a letter only ("Bên A"): the role may follow it in a bracket.
_LETTER_ONLY_RE: Final = re.compile(r"(?:ben|nguoi|party)\s+[a-z0-9]$")
# A role in a bracket after the colon: "BÊN A: (Bên bán)".
_BRACKET_AFTER_RE: Final = re.compile(r"\(([^()]+)\)")
# A dash before the name of an organisation, with no colon: "BÊN A - BÊN BÁN - Công ty ...".
_DASH_RE: Final = re.compile(r"\s[\-\u2013\u2014]\s+")
# English headings of a party: "The Seller:", "Party A:".
_ENGLISH_HEADING_RE: Final = re.compile(rf"(?P<role>{ENGLISH_PARTY})\s*(?=:|\(|$)")
# A representative is no party: "Người đại diện", "Người liên hệ", "Người ký".
_NOT_A_HEADING_RE: Final = re.compile(r"nguoi\s+(?:dai dien|lien he|ky)(?!\w)")
# "Đại diện bên A:" names the representative of a party: the role is the party's letter.
_LEAD_RE: Final = re.compile(r"dai dien\s+")
# A representative after "Đại diện bên A:" is a person, not the party.
_PERSON_RE: Final = re.compile(r"\s*:?\s*(?:ong|ba)(?!\w)")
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


def _dash_before_name(text: str) -> re.Match[str] | None:
    """The first dash that is followed by the name of an organisation, or None."""
    for match in _DASH_RE.finditer(text):
        if starts_with_any(fold(text[match.end() :]), NAME_STRONG_STARTS):
            return match
    return None


def _split(text: str) -> tuple[int, int, bool]:
    """(end of the head, offset of the text after it, closed). The head ends at a colon, or at a
    dash before an organisation's name (closed); without either it is the whole line (open)."""
    colon = text.find(":")
    if colon >= 0:
        return colon, _after_colon(text, colon), True
    dash = _dash_before_name(text)
    if dash is not None:
        return dash.start(), dash.end(), True
    return len(text), len(text), False


def _role_in_bracket_after(text: str, rest: int) -> tuple[str, int] | None:
    """The role in a bracket that follows the colon: "BÊN A: (Bên bán)" is the role "Bên bán"."""
    match = _BRACKET_AFTER_RE.match(text, rest)
    if match is None:
        return None
    reading = read_role(match.group(1), closed=True)
    if reading is None or _LETTER_ONLY_RE.search(fold(reading.role)):
        return None
    return reading.role, match.end()


def _role_heading(line: Line, folded: str) -> Heading | None:
    """The role of a heading read by ``heading_parts``: the head is the text before the colon."""
    if _NOT_A_HEADING_RE.match(folded):
        return None
    lead = _LEAD_RE.match(folded)
    head_end, rest, closed = _split(line.text)
    head = line.text[0 if lead is None else lead.end() : head_end]
    name_below = closed and not line.text[rest:].strip()
    reading = read_role(head, closed=closed, name_below=name_below)
    if reading is None:
        return None
    if lead is not None and _PERSON_RE.match(folded, head_end) is not None:
        return None
    bracket = _role_in_bracket_after(line.text, rest) if closed else None
    if bracket is not None and _LETTER_ONLY_RE.search(fold(reading.role)):
        return Heading(bracket[0], line.start, line.start + bracket[1], reading.doubts)
    return Heading(reading.role, line.start, line.start + rest, reading.doubts)


def _english_heading(line: Line, folded: str) -> Heading | None:
    """An English heading with no Vietnamese part: "The Seller:"."""
    match = _ENGLISH_HEADING_RE.match(folded)
    if match is None:
        return None
    role = line.text[match.start("role") : match.end("role")].rstrip()
    return Heading(role, line.start, line.start + _after_colon(line.text, match.end("role")))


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
    heading = _role_heading(line, folded) or _english_heading(line, folded)
    return heading or _joined_heading(line, folded)


def bidder_letter(text: str) -> str:
    """The letter of a heading such as "Chủ đầu tư (Bên A)"; "" when there is none."""
    colon = text.find(":")
    head = text if colon < 0 else text[:colon]
    reading = read_role(head, closed=colon >= 0)
    return "" if reading is None else reading.letter
