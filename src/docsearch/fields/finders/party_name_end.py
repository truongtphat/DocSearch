"""Where a party's name ends before its representative (M15-T38).

"Công ty TNHH Mẫu Một, do bà Trần Thị Mẫu, Giám đốc, đại diện." is the name "Công ty TNHH Mẫu
Một". A representative starts at a comma, a semicolon or an opening bracket, then "do" written as
"do" (no accent), then a title (ông, bà, Mr, Mrs, Ms), or "đại diện" later on the line, or the end
of the line: a sure cut. "represented by", with or without a comma or a bracket, is a sure cut
too. " do ông" or " do bà" with no such mark before it is a cut with the doubt ``name_cut``. A
comma, a semicolon or a slash left in the name after the cut gives ``name_cut`` as well, except a
comma before a legal ending ("Co., Ltd").
Matching is on the folded text, which keeps its length. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from docsearch.fields.matching import fold

LEGAL_ENDS: Final[frozenset[str]] = frozenset({"ltd", "inc", "llc", "jsc", "corp"})
_LEGAL_END_ALT: Final = "|".join(sorted(LEGAL_ENDS))
# An opening bracket counts like the comma. The look-ahead for "đại diện" is bounded: a Word
# paragraph is one line, and an open-ended look-ahead repeats on every "do" of a long line.
_SURE_DO_RE: Final = re.compile(
    r"[,;(]\s*(?P<do>do)(?!\w)(?=\s+(?:ong|ba|mr|mrs|ms)(?!\w)|.{0,300}?\bdai dien\b|\s*$)"
)
_NO_COMMA_DO_RE: Final = re.compile(r"\s(?P<do>do)\s+(?:ong|ba)(?!\w)")
_REPRESENTED_RE: Final = re.compile(r"[,(]?\s*represented by(?!\w)")
_INNER_MARK_RE: Final = re.compile(rf"[;/]|,(?!\s*(?:{_LEGAL_END_ALT})(?!\w))")
_JOIN_LEGAL_RE: Final = re.compile(rf"\s*(?:{_LEGAL_END_ALT})(?!\w)")


@dataclass(frozen=True, slots=True)
class Representative:
    """Where a representative starts, and whether that cut is sure.

    Attributes:
        offset: Offset of the cut in the text searched (absolute when returned by the finder).
        sure: True for a cut that needs no doubt; False gives the doubt ``name_cut``.
    """

    offset: int
    sure: bool


def _first_match(
    window: str, folded: str, pattern: re.Pattern[str], sure: bool
) -> Representative | None:
    """The first match of ``pattern`` whose "do", when it has one, is written as "do"."""
    for match in pattern.finditer(folded):
        if (
            "do" in pattern.groupindex
            and window[match.start("do") : match.end("do")].lower() != "do"
        ):
            continue
        return Representative(match.start(), sure)
    return None


def find_representative(text: str, start: int, end: int) -> Representative | None:
    """The earliest cut of a representative in ``text[start:end]``, or None.

    The offset is absolute: it is an offset of ``text``. The name ends there.
    """
    window = text[start:end]
    folded = fold(window)
    cuts = [
        _first_match(window, folded, _SURE_DO_RE, sure=True),
        _first_match(window, folded, _REPRESENTED_RE, sure=True),
        _first_match(window, folded, _NO_COMMA_DO_RE, sure=False),
    ]
    found = [cut for cut in cuts if cut is not None]
    if not found:
        return None
    best = min(found, key=lambda cut: cut.offset)
    return Representative(start + best.offset, best.sure)


def has_inner_mark(name: str) -> bool:
    """True when a comma, a semicolon or a slash is left inside the name (not "Co., Ltd")."""
    return _INNER_MARK_RE.search(fold(name)) is not None


def joins_with_mark(gap: str, following: str) -> bool:
    """True when a comma, a semicolon or a slash stands between two joined parts of a name.

    ``gap`` is the page text between the parts and ``following`` the text of the second part. A
    comma before a legal ending ("Co., Ltd") is no mark.
    """
    folded = fold(gap)
    if ";" in folded or "/" in folded:
        return True
    return "," in folded and _JOIN_LEGAL_RE.match(fold(following)) is None
