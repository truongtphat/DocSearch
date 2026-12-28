"""A party written as one sentence with its given roles (M15-T44, step 3).

"<name>, địa chỉ ..., (sau đây gọi là "Bên mua" hoặc "Bên B")." is one party, on one line or wrapped
over two or three. The name ends before ", địa chỉ" (``party_lines.read_name``); the address is
never a name. The role is the descriptive one of the given roles in the bracket: "Bên nhận thầu"
rather than the letter "Bên B". The bracket must close at the end of a line, before a full stop or
a semicolon, so that a clause in the middle of a sentence is no party. Pure, no I/O.
Never log the text passed in.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import ROLE_UNCLEAR, Line
from docsearch.fields.finders.party_blocks import PartyBlock, party_block
from docsearch.fields.finders.party_headings import role_heading
from docsearch.fields.finders.party_lines import read_name
from docsearch.fields.matching import fold, starts_with_any
from docsearch.fields.role_words import NAME_STRONG_STARTS

WINDOW_LINES: Final = 3
# The given roles, in a bracket or after a comma or a semicolon, closing at the end of a line.
_GIVEN_BRACKET_RE: Final = re.compile(
    r"(?:\(|,|;)\s*(?P<inner>(?:sau day goi tat la|sau day goi la|goi tat la|goi la)\s"
    r"[^()]{1,200}?)\)?[ \t]*[.;]?[ \t]*(?=\n|$)"
)
_SPLIT_RE: Final = re.compile(r"\s*(?:,|;|hoặc|và)\s*", re.IGNORECASE)
_ROLE_IN_PIECE_RE: Final = re.compile(r"(?:ben|nguoi)\s+[^\s\"“”']+(?:\s+[^\s\"“”']+){0,3}")
_LETTER_ROLE_RE: Final = re.compile(r"(?:ben|nguoi|party)\s[a-z0-9]")
# A field after the name, behind its comma: the address, the seat or the representative.
_FIELD_AFTER_RE: Final = re.compile(r",\s*(?:dia chi|tru so|dai dien|do\s)")
# A field label that starts a line (exact words, no fuzzy match).
_LABEL_START_RE: Final = re.compile(
    r"(?:dia chi|tru so|ma so thue|mst|dien thoai|tai khoan|dai dien|chuc vu|email|fax)(?!\w)"
)


def _given_roles(inner: str) -> list[str]:
    """The roles written in the bracket, as written: "Bên mua" and "Bên B" of two given forms."""
    roles: list[str] = []
    for piece in _SPLIT_RE.split(inner):
        match = _ROLE_IN_PIECE_RE.search(fold(piece))
        if match is not None:
            roles.append(" ".join(piece[match.start() : match.end()].split()))
    return roles


def _choose_role(roles: list[str]) -> tuple[str, bool] | None:
    """The descriptive role, or the letter when there is no other; the flag is True when two
    different descriptive roles are given (a doubt)."""
    described = [role for role in roles if _LETTER_ROLE_RE.fullmatch(fold(role)) is None]
    if described:
        return described[0], len(set(map(fold, described))) > 1
    return (roles[0], False) if roles else None


def _bracket_line(lines: tuple[Line, ...], index: int, last: int, open_at: int) -> int:
    """Index of the line that holds offset ``open_at``, from ``index`` to ``last``."""
    for position in range(index, last + 1):
        if open_at <= lines[position].end:
            return position
    return last


def _wrapped_sentence(
    page: PageText, lines: tuple[Line, ...], index: int, bracket: int, open_at: int
) -> bool:
    """True when the sentence runs on from line ``index`` to the bracket: each line but the last
    ends with a comma or a semicolon, and a field (address, seat, representative) follows the name.
    """
    for position in range(index, bracket + 1):
        if position < bracket and lines[position].text.rstrip().endswith((".", ";", ":")):
            return False
        if position > index and _starts_new_party(lines[position]):
            return False
    return _FIELD_AFTER_RE.search(fold(page.text[lines[index].start : open_at])) is not None


def _starts_new_party(line: Line) -> bool:
    """A line that starts a new party: a role heading, a field label, or the strong start of an
    organisation's name. Labels are matched exactly: a fuzzy match reads "Giả Lập" as "Giấy"."""
    folded = fold(line.text)
    return (
        role_heading(line) is not None
        or _LABEL_START_RE.match(folded) is not None
        or starts_with_any(line.text, NAME_STRONG_STARTS)
    )


def sentence_block(page: PageText, lines: tuple[Line, ...], index: int) -> PartyBlock | None:
    """The party whose sentence starts at line ``index`` and closes with its given role bracket."""
    last = min(index + WINDOW_LINES - 1, len(lines) - 1)
    base = lines[index].start
    window = page.text[base : lines[last].end]
    match = _GIVEN_BRACKET_RE.search(fold(window))
    if match is None or role_heading(lines[index]) is not None:
        return None
    open_at = base + match.start()
    bracket = _bracket_line(lines, index, last, open_at)
    if not _wrapped_sentence(page, lines, index, bracket, open_at):
        return None
    name = read_name(page, lines[index].start, open_at)
    if name is None:
        return None
    chosen = _choose_role(_given_roles(window[match.start("inner") : match.end("inner")]))
    if chosen is None:
        return None
    role, doubtful = chosen
    doubts = (ROLE_UNCLEAR,) if doubtful else ()
    return party_block(page, role, name, doubts, start=lines[index].start, end=base + match.end())
