"""The pairing of the parties read from a contract (M15-T44): a party read alone, or read as the
second one with no first party, is unpaired. Its role, name and tax code are check.

A contract has two parties or more, often "A" and "B" (or 1 and 2). When the first party read is
the B one with no A, or the only party read has no letter, one was missed: the index may be wrong.
Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.fields.finders.party_blocks import PartyBlock
from docsearch.fields.matching import fold

UNPAIRED: Final = "unpaired_party"  # doubt: the party is read alone, or as B with no A (M15-T44)
_LETTER_RE: Final = re.compile(r"(?:ben|nguoi|party)\s([a-z0-9])(?!\w)")
_FIRST_LETTERS: Final[dict[str, str]] = {"a": "a", "1": "a", "b": "b", "2": "b"}


def party_letter(block: PartyBlock) -> str:
    """The letter of a party on its first line, folded: "a" for "BÊN A", "b" for "Party 2"; "" when
    the first line has none."""
    first = block.raw.split("\n", 1)[0]
    match = _LETTER_RE.search(fold(first))
    return "" if match is None else _FIRST_LETTERS.get(match.group(1), "")


def is_unpaired(letters: Sequence[str]) -> bool:
    """True when another party was surely missed: the first party read is B with no A, or the only
    party read has no letter A. Its index may be wrong. A lone A party has the right index."""
    if "a" in letters or not letters:
        return False
    return letters[0] == "b" or len(letters) == 1
