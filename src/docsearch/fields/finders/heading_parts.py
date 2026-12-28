"""The parts of a role heading (M15-T44): its letter, its descriptive role and its English halves.

A heading is the text before its colon, or the whole line when there is none. It is split at
brackets and at the joints "/", a dash and "là". Each part is a letter ("Bên A", "Party B", a
single letter or digit), a role ("Bên bán", "Chủ đầu tư", a word of ``ROLE_WORDS``), an English
half ("LENDER", "service provider") or unknown. The role is the descriptive parts, the letters
left out, in the order written. A part that is unknown, or a second role that is no bracket
of a bidder, gives the doubt ``role_unclear``: the role is then never sure. Pure, no I/O.
Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.finders.base import ROLE_UNCLEAR
from docsearch.fields.matching import fold
from docsearch.fields.role_words import ENGLISH_ROLES, ROLE_WORDS

LETTER: Final = "letter"
ROLE: Final = "role"
ENGLISH: Final = "english"
UNKNOWN: Final = "unknown"
MAX_ROLE_WORDS: Final = 5
_BRACKET_RE: Final = re.compile(r"\(([^()]*)\)")
_JOINT_RE: Final = re.compile(r"\s*/\s*|\s+[\-\u2013\u2014]\s+|\s+là\s+", re.IGNORECASE)
_GIVEN_RE: Final = re.compile(
    r"(?:sau day goi tat la|sau day goi la|goi tat la|goi la)\s+[\"'\u201c\u201d]?"
)
_LETTER_RE: Final = re.compile(r"(?:ben|nguoi|party)\s[a-z0-9]")
_PARTY_WORD_RE: Final = re.compile(r"(?:ben|nguoi)(?!\w)")
_ROLE_START_RE: Final = re.compile(r"(?:ben|nguoi)\s")
_ROLE_WORDS_FOLDED: Final = tuple(fold(word) for word in ROLE_WORDS)
# A head without any of these words has no party part: most lines of a contract.
_ANY_ROLE_RE: Final = re.compile("ben|nguoi|party|" + "|".join(map(re.escape, _ROLE_WORDS_FOLDED)))
_QUOTES: Final = "\"'\u201c\u201d"


@dataclass(frozen=True, slots=True)
class Part:
    """One part of a heading: its kind, its text as written, whether it is in a bracket, and
    whether a slash stands before it."""

    kind: str
    text: str
    bracket: bool
    slash: bool


@dataclass(frozen=True, slots=True)
class RoleReading:
    """The role of a heading, its letter ("" when none) and its doubts."""

    role: str
    letter: str
    doubts: tuple[str, ...]


def _outside(text: str, slash: bool) -> list[tuple[str, bool, bool]]:
    """The parts outside brackets; ``slash`` tells if a slash stands before the first one."""
    out: list[tuple[str, bool, bool]] = []
    position = 0
    for match in _JOINT_RE.finditer(text):
        out.append((text[position : match.start()], False, slash))
        slash = match.group().strip() == "/"
        position = match.end()
    out.append((text[position:], False, slash))
    return out


def _pieces(head: str) -> list[tuple[str, bool, bool]]:
    """``(text, in_bracket, slash)`` for every non-blank piece of the heading, in order."""
    out: list[tuple[str, bool, bool]] = []
    position = 0
    slash = False
    for match in _BRACKET_RE.finditer(head):
        out += _outside(head[position : match.start()], slash)
        out.append((match.group(1), True, False))
        position = match.end()
        slash = False
    out += _outside(head[position:], slash)
    return [(text.strip(), bracket, flag) for text, bracket, flag in out if text.strip()]


def _without_given(text: str) -> str:
    """A bracket text without "sau đây gọi là" and its quotes: "Bên A" for "gọi là Bên A"."""
    match = _GIVEN_RE.match(fold(text))
    stripped = text if match is None else text[match.end() :]
    return stripped.strip().strip(_QUOTES).strip()


def _is_role(folded: str) -> bool:
    if _ROLE_START_RE.match(folded) and len(folded.split()) <= MAX_ROLE_WORDS:
        return len(_PARTY_WORD_RE.findall(folded)) == 1
    return (
        any(folded == word or folded.startswith(word + " ") for word in _ROLE_WORDS_FOLDED)
        and len(folded.split()) <= MAX_ROLE_WORDS
    )


def _is_english(text: str) -> bool:
    """True for a closed English party role, optionally after "the": "THE SELLER", "lender"."""
    phrase = " ".join(text.lower().split())
    if phrase.startswith("the "):
        phrase = phrase[len("the ") :]
    return text.isascii() and phrase in ENGLISH_ROLES


def _is_bracket_role(folded: str) -> bool:
    """A role in a bracket may be longer than five words ("BÊN A (BÊN BÁN HÀNG ...)"): one party
    word, then the role. The length is a doubt (``read_role``), not a refusal."""
    return _ROLE_START_RE.match(folded) is not None and len(_PARTY_WORD_RE.findall(folded)) == 1


def _kind(text: str, bracket: bool = False) -> str:
    folded = fold(text)
    if _LETTER_RE.fullmatch(folded):
        return LETTER
    if _is_role(folded) or (bracket and _is_bracket_role(folded)):
        return ROLE
    return ENGLISH if _is_english(text) else UNKNOWN


def parse_parts(head: str) -> tuple[Part, ...]:
    """The parts of a heading (the text before its colon, or the whole line)."""
    parts: list[Part] = []
    for piece, bracket, slash in _pieces(head):
        text = _without_given(piece) if bracket else piece
        if text:
            parts.append(Part(_kind(text, bracket), text, bracket, slash))
    return tuple(parts)


def _is_party(part: Part) -> bool:
    if part.kind == LETTER:
        return True
    return part.kind == ROLE and _PARTY_WORD_RE.match(fold(part.text)) is not None


def _letter(parts: tuple[Part, ...]) -> str:
    for part in parts:
        if part.kind == LETTER:
            return fold(part.text).split()[-1]
    return ""


def _is_bidder_role(part: Part) -> bool:
    """A role that is no "Bên" or "Người" word: "Chủ đầu tư", "Nhà thầu"."""
    return part.kind == ROLE and _PARTY_WORD_RE.match(fold(part.text)) is None


def _english_party_role(parts: tuple[Part, ...]) -> str:
    """The English party role: "Party A (service provider)", the letter and its English bracket.

    The Vietnamese half after a slash is the same role and is left out."""
    text = parts[0].text
    for part in parts[1:]:
        if part.slash or part.kind != ENGLISH or not part.bracket:
            break
        text += f" ({part.text})"
    return text


def _joined(kept: list[Part]) -> str:
    """The kept parts as written; an English bracket stays in brackets beside another part
    ("BÊN CHO VAY (LENDER)") and is bare when it is the whole role ("THE SELLER")."""
    text = ""
    for index, part in enumerate(kept):
        if index:
            text += " / " if part.slash else " "
        text += f"({part.text})" if part.bracket and len(kept) > 1 else part.text
    return text


def _bidder_role(parts: tuple[Part, ...]) -> Part | None:
    """The bracket role of a bidder heading ("Nhà thầu (Bên bán)"): the role in the bracket, when
    every other role of the heading is a word of ``role_words.ROLE_WORDS``."""
    brackets = [p for p in parts if p.kind == ROLE and p.bracket]
    if not brackets:
        return None
    others = [p for p in parts if p.kind == ROLE and not p.bracket]
    if all(_is_bidder_role(p) for p in others):
        return brackets[0]
    return None


def _role_text(parts: tuple[Part, ...]) -> tuple[str, bool]:
    """The role as written, and whether it is doubtful (two roles, or a role in a bracket)."""
    if parts[0].kind == LETTER and fold(parts[0].text).startswith("party"):
        return _english_party_role(parts), False
    bidder = _bidder_role(parts)
    if bidder is not None:
        return bidder.text, False
    kept = [p for p in parts if p.kind == ENGLISH or (p.kind == ROLE and not p.bracket)]
    if not kept:
        return next(p.text for p in parts if p.kind == LETTER), False
    doubtful = sum(1 for p in kept if p.kind == ROLE) > 1 or any(
        p.kind == ROLE and p.bracket for p in parts
    )
    return _joined(kept), doubtful


def _cannot_be_heading(head: str, closed: bool) -> bool:
    """A quick test that is only true for lines the full reading refuses too: no word of a party,
    or one long piece with no colon. It keeps long contracts fast."""
    if _ANY_ROLE_RE.search(fold(head)) is None:
        return True
    one_long_piece = "(" not in head and len(head.split()) > MAX_ROLE_WORDS
    return not closed and one_long_piece and _JOINT_RE.search(head) is None


def read_role(head: str, *, closed: bool, name_below: bool = False) -> RoleReading | None:
    """The role of a heading, or None when the head is no role heading.

    ``closed`` is True when the head ends at a colon; ``name_below`` when nothing follows the colon
    on its line. A head without a colon must be a complete heading: a letter or a bracketed role,
    or one role of at most five words. A head with a part that is no role and no letter is read
    with the doubt ``role_unclear`` only when it is closed.
    """
    if head.lstrip().startswith("("):  # "(sau đây gọi là Bên B)" on a line is no heading
        return None
    if _cannot_be_heading(head, closed):
        return None
    parts = parse_parts(head)
    if not parts or not (any(_is_party(p) for p in parts) or _bidder_alone(parts, name_below)):
        return None
    unknown = any(p.kind == UNKNOWN for p in parts)
    if unknown and not closed:
        return None
    if not closed and not _complete_without_colon(parts):
        return None
    role, doubtful = _role_text(parts)
    long_role = any(p.kind == ROLE and len(p.text.split()) > MAX_ROLE_WORDS for p in parts)
    doubts = (ROLE_UNCLEAR,) if unknown or doubtful or long_role else ()
    return RoleReading(role, _letter(parts), doubts)


def _bidder_alone(parts: tuple[Part, ...], name_below: bool) -> bool:
    """A bidder role alone on its line, with its name on the next line: "CHỦ ĐẦU TƯ:" and "Công
    ty ...". A name on the same line is not read (M15-T39 test: "Nhà thầu: X" gives no party)."""
    return name_below and len(parts) == 1 and _is_bidder_role(parts[0]) and not parts[0].bracket


def _complete_without_colon(parts: tuple[Part, ...]) -> bool:
    if any(p.kind == LETTER or p.bracket for p in parts):
        return True
    return len(parts) == 1 and len(parts[0].text.split()) <= MAX_ROLE_WORDS
