"""One party per name, role and role letter (M15-T05, moved from ``parties`` in M15-T44).

Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.finders.party_blocks import PartyBlock
from docsearch.fields.finders.party_headings import bidder_letter
from docsearch.fields.matching import fold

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


def unique(blocks: list[PartyBlock]) -> tuple[PartyBlock, ...]:
    """One party per folded name, per role and per role letter: the first mention wins.

    A party with a role replaces the role-less mention of its firm that stands before it: the
    letterhead names the firm, the heading of the party names it with its role (M15-T44).
    """
    seen_names: set[str] = set()
    seen_roles: set[str] = set()
    seen_letters: set[str] = set()
    kept: list[PartyBlock] = []
    for block in blocks:
        name_key, role_key, letter = fold(block.name), fold(block.role), _letter(block)
        if (role_key and role_key in seen_roles) or (letter and letter in seen_letters):
            continue
        if name_key in seen_names:
            if not _replace_roleless(kept, block, name_key):
                continue
        else:
            kept.append(block)
        seen_names.add(name_key)
        seen_roles.update({role_key} if role_key else set())
        seen_letters.update({letter} if letter else set())
    return tuple(sorted(kept, key=lambda item: item.span.start))


def _replace_roleless(kept: list[PartyBlock], block: PartyBlock, name_key: str) -> bool:
    """Replace the role-less block of the same firm by ``block`` when it has a role; else False."""
    if not block.role:
        return False
    for index, earlier in enumerate(kept):
        if not earlier.role and fold(earlier.name) == name_key:
            kept[index] = block
            return True
    return False
