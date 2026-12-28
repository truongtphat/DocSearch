"""Party finder (M15-T05): the parties of a contract, each with its role and its name.

Two layouts give a party. A role heading ("Bên A:", "1. Bên bán:", "- BÊN A", "ĐẠI DIỆN BÊN A")
with the name after its ":" or on the next line, where a name in capitals may wrap onto one more
line. Or a name standing alone above a run of label lines ("Địa chỉ", "Trụ sở", "Mã số thuế",
"Đại diện", "Chức vụ", "Điện thoại", "Tài khoản", "Email", "Fax", "Giấy ... số"): the run needs
two labels within four lines, one of them an address, seat, tax code or representative. The role
of such a party comes from a heading above the name, else a "gọi là Bên ..." line; without one the
role is "" and the doubts say so. Numbering and bullets are not part of a name. A label line is
never a name, a blank form line is never a name, and a role already taken is not a new party.
A name ends before its representative ("do bà ...", see ``party_name_end``); a cut name is never
joined with the next line (M15-T38). A bidder heading ("Nhà thầu (Bên bán): X") gives its party
(M15-T39), and a name line that is the wrapped end of an address or bank line above it is no party.
A party line with a representative whose "(sau đây gọi là Bên B)" wraps onto the next line is one
party on two lines (M15-T41).
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.base import PageText
from docsearch.fields.finders.base import (
    LAYOUT_NAME,
    NAME_CUT,
    NO_ROLE,
    Line,
    page_lines_at,
)
from docsearch.fields.finders.party_blocks import PartyBlock, party_block
from docsearch.fields.finders.party_headings import bidder_letter
from docsearch.fields.finders.party_lines import (
    GIVEN_ROLE_RE,
    KEY_LABEL_LINES,
    Name,
    given_role,
    is_caps,
    is_label,
    is_name_line,
    read_name,
    role_bracket_open,
    role_heading,
    strip_numbering,
    wraps_label_line,
)
from docsearch.fields.finders.party_name_end import joins_with_mark
from docsearch.fields.matching import fold, starts_with_any

__all__ = ["PartyBlock", "find_parties"]  # PartyBlock moved to party_blocks (M15-T41)


def _merged(*groups: tuple[str, ...]) -> tuple[str, ...]:
    """The codes of all groups, each once, in order."""
    return tuple(dict.fromkeys(code for group in groups for code in group))


def _join(page: PageText, first: Name, second: Name) -> Name:
    """Two lines of one name: the text of both, the doubts of both, and ``name_cut`` when a mark
    (a comma, a semicolon or a slash) stands between them in the page text (M15-T38)."""
    text = f"{first.text} {second.text}"
    gap = page.text[first.end : second.start]
    marks = (NAME_CUT,) if joins_with_mark(gap, second.text) else ()
    return Name(text, None, first.start, second.end, _merged(first.doubts, second.doubts, marks))


def _continuation(page: PageText, first: Name, nxt: Line) -> Name | None:
    """A name in capitals wrapped onto the next line (both lines in capitals, no colon)."""
    if not is_name_line(nxt) or ":" in nxt.text or not is_caps(first.text):
        return None
    if not is_caps(nxt.text):
        return None
    second = read_name(page, nxt.start, nxt.end)
    if second is None or second.role is not None:
        return None
    return _join(page, first, second)


def _extend(page: PageText, lines: tuple[Line, ...], index: int, name: Name) -> Name:
    """The name with its capitals continuation line, unless the name was cut (M15-T38)."""
    if name.role is None and not name.cut and index + 1 < len(lines):
        joined = _continuation(page, name, lines[index + 1])
        if joined is not None:
            return joined
    return name


def _heading_block(page: PageText, lines: tuple[Line, ...], index: int) -> PartyBlock | None:
    """A party whose role heading starts line ``index``; the name is on the line or the next."""
    heading = role_heading(lines[index])
    if heading is None:
        return None
    line = lines[index]
    if heading.rest < line.end:
        found = read_name(page, heading.rest, line.end)
        name_index = index
    elif index + 1 < len(lines) and is_name_line(lines[index + 1]):
        nxt = lines[index + 1]
        found = read_name(page, nxt.start, nxt.end)
        name_index = index + 1
    else:
        return None
    if found is None:
        return None
    name = _extend(page, lines, name_index, found)
    return party_block(page, found.role or heading.role, name, heading.doubts, start=heading.start)


def _heading_above(lines: tuple[Line, ...], index: int) -> str | None:
    """The role of a heading on the line at ``index``, or None."""
    if index < 0:
        return None
    heading = role_heading(lines[index])
    return None if heading is None else heading.role


def _goi_la_in(page: PageText, lines: tuple[Line, ...], first: int, last: int) -> str | None:
    """The role of a "gọi là Bên ..." line among ``lines[first:last + 1]``, or None."""
    for line in lines[first : last + 1]:
        _cut, role = given_role(page, line.start, line.end)
        if role is not None:
            return role
    return None


def _run_end(lines: tuple[Line, ...], start: int) -> int:
    """Index of the last label line of the run that starts at ``start``."""
    end = start
    while end + 1 < len(lines) and is_label(lines[end + 1]):
        end += 1
    return end


def _run_block(page: PageText, lines: tuple[Line, ...], index: int) -> PartyBlock | None:
    """A party whose name stands alone above a run of label lines (``index`` starts the run)."""
    if index == 0 or not is_label(lines[index]) or is_label(lines[index - 1]):
        return None
    end = _run_end(lines, index)
    run = lines[index : end + 1]
    if len(run) < 2 or not any(starts_with_any(line.text, KEY_LABEL_LINES) for line in run[:4]):
        return None
    name_line = lines[index - 1]
    if not is_name_line(name_line):
        return None
    if index >= 2 and wraps_label_line(lines[index - 2], name_line):
        return None
    found = read_name(page, name_line.start, name_line.end)
    if found is None:
        return None
    name_index = index - 1
    if name_index > 0 and is_caps(name_line.text) and is_name_line(lines[name_index - 1]):
        above = read_name(page, lines[name_index - 1].start, lines[name_index - 1].end)
        if above is not None and above.role is None and is_caps(above.text):
            found = _join(page, above, found)
            name_index -= 1
    role = (
        _heading_above(lines, name_index - 1)
        or found.role
        or _goi_la_in(page, lines, index, end + 1 if end + 1 < len(lines) else end)
    )
    doubts = (LAYOUT_NAME,) if role else (LAYOUT_NAME, NO_ROLE)
    return party_block(page, role or "", found, doubts, end=lines[end].end)


def _parenthesis_block(page: PageText, line: Line) -> PartyBlock | None:
    """A party named on its own line with "(sau đây gọi là Bên A)" at the end, and no comma."""
    match = GIVEN_ROLE_RE.search(fold(line.text))
    if match is None or match.end() != len(line.text):
        return None
    found = read_name(page, line.start, line.start + match.start())
    if found is None or "," in found.text:
        return None
    role = line.text[match.start("role") : match.end("role")]
    return party_block(page, role, found, end=line.end)


def _wrapped_block(page: PageText, lines: tuple[Line, ...], index: int) -> PartyBlock | None:
    """A party whose line ``index`` holds the name and whose role wraps onto line ``index + 1``.

    The role "gọi là Bên B" may start on either line; its break becomes one space. The name is
    read from line ``index`` up to the role, so it is cut before its representative (M15-T41).
    A role that is complete on its own line, or a bracket that is never closed, does not wrap.
    """
    if index + 1 >= len(lines):
        return None
    first, second = lines[index], lines[index + 1]
    if is_label(second) or role_heading(second) is not None:
        return None
    own = GIVEN_ROLE_RE.search(fold(first.text))
    if own is not None and not role_bracket_open(own):
        return None
    joined = page.text[first.start : second.end]
    match = GIVEN_ROLE_RE.search(fold(joined))
    if match is None or match.end() != len(joined) or role_bracket_open(match):
        return None
    found = read_name(page, first.start, min(first.end, first.start + match.start()))
    if found is None or not found.cut or "," in found.text:
        return None
    role = " ".join(joined[match.start("role") : match.end("role")].split())
    return party_block(page, role, found, end=second.end)


def _block(page: PageText, lines: tuple[Line, ...], index: int) -> PartyBlock | None:
    """The party that starts at line ``index``, by the first layout that gives one."""
    heading = _heading_block(page, lines, index)
    if heading is not None:
        return heading
    run = _run_block(page, lines, index)
    if run is not None:
        return run
    wrapped = _wrapped_block(page, lines, index)
    return wrapped if wrapped is not None else _parenthesis_block(page, lines[index])


# A role letter stands alone before its bracket, colon or line end: "Bên A", "Bên B (Bên ...)".
_LETTER_RE: Final = re.compile(r"(?:dai dien\s+)?(?:ben|nguoi)\s+([a-z0-9])\s*(?=\(|:|$)")


def _letter(block: PartyBlock) -> str:
    """The letter of a heading such as "Bên B (Bên nhận thầu)" or "Đại diện bên B"; "" if none.

    A role keeps its letter when the heading names the descriptive role: "Bên B" and
    "Bên nhận thầu" are one party. A representative line ("Đại diện bên B:") is no new party.
    A bidder heading keeps the letter in its bracket: "Chủ đầu tư (Bên A)" (M15-T39).
    """
    raw = block.raw.strip().partition("\n")[0]  # the heading line, without a name below it
    match = _LETTER_RE.match(fold(raw))
    return bidder_letter(raw) if match is None else match.group(1)


def _unique(blocks: list[PartyBlock]) -> tuple[PartyBlock, ...]:
    """One party per folded name, per role and per role letter: the first mention wins."""
    seen_names: set[str] = set()
    seen_roles: set[str] = set()
    seen_letters: set[str] = set()
    kept: list[PartyBlock] = []
    for block in blocks:
        name_key, role_key, letter = fold(block.name), fold(block.role), _letter(block)
        if name_key in seen_names or (role_key and role_key in seen_roles):
            continue
        if letter and letter in seen_letters:
            continue
        seen_names.add(name_key)
        if role_key:
            seen_roles.add(role_key)
        if letter:
            seen_letters.add(letter)
        kept.append(block)
    return tuple(sorted(kept, key=lambda item: item.span.start))


def find_parties(page: PageText) -> tuple[PartyBlock, ...]:
    """The parties of the page in order; the same name or role twice is one party."""
    lines = tuple(strip_numbering(line) for line in page_lines_at(page))
    blocks: list[PartyBlock] = []
    for index in range(len(lines)):
        block = _block(page, lines, index)
        if block is not None:
            blocks.append(block)
    return _unique(blocks)
