"""Where a party's name ends on its line (M15-T13): another field may follow it without a colon.

"Công ty TNHH Mẫu Một - MST 0101234567" holds a name and a tax code. The name ends before the
first word that surely starts another field: the label of an address, a phone or a tax code, or a
long number. Short labels ("MST", "ĐT", "Tel") count only before a figure, because they are also
parts of names ("Công ty ĐT XD …"). After a comma or a dash between words an address may follow
("…, Hà Nội") or the name may go on ("Sản xuất, Thương mại"): such a name stays whole, never sure.
Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from typing import Final

from docsearch.domain.preview import WordBox
from docsearch.fields.invoices import labels as lab
from docsearch.fields.layout import LayoutCell
from docsearch.fields.matching import tokens

LONG_NUMBER: Final = 8  # figures of a tax code, a phone or an account; a name has fewer
_FIELD_STARTS: Final = tuple(tuple(tokens(label)) for label in lab.NAME_END_LABELS)
_BEFORE_FIGURE: Final = tuple(tuple(tokens(label)) for label in lab.NAME_END_BEFORE_FIGURE)

_OPEN_MARKS: Final = ",;|/"
_LEGAL_ENDS: Final = frozenset({"ltd", "inc", "llc", "jsc", "corp"})  # "Co., Ltd" is one name


def _is_mark(word: WordBox) -> bool:
    """True for a word without a letter or a figure: a dash, a slash, a bracket."""
    return not any(char.isalnum() for char in word.text)


def _has_figure(token: str) -> bool:
    return any(char.isdigit() for char in token)


def _starts_field(words: Sequence[str]) -> bool:
    """True when another field starts at the first of these words."""
    if sum(char.isdigit() for char in words[0]) >= LONG_NUMBER:
        return True
    if any(tuple(words[: len(label)]) == label for label in _FIELD_STARTS):
        return True
    return any(
        tuple(words[: len(label)]) == label
        and len(words) > len(label)
        and _has_figure(words[len(label)])
        for label in _BEFORE_FIGURE
    )


def _field_start(words: Sequence[WordBox]) -> int:
    """The index of the first word of another field, or the number of words when there is none."""
    found = [(token, index) for index, word in enumerate(words) for token in tokens(word.text)]
    folded = [token for token, _index in found]
    starts = (index for at, (_t, index) in enumerate(found) if _starts_field(folded[at:]))
    return next(starts, len(words))


def has_open_mark(cell: LayoutCell) -> bool:
    """True when a comma, a slash or a dash between two words may end the name before its end."""
    for word, following in pairwise(cell.words):
        after = tokens(following.text)
        if after and after[0] in _LEGAL_ENDS:
            continue
        if _is_mark(word) or word.text[-1] in _OPEN_MARKS:
            return True
    return False


def name_part(cell: LayoutCell) -> tuple[LayoutCell | None, bool]:
    """The cell of the name alone, without marks at its ends, and whether a field was cut off.

    None when no word is left (the cell starts with another field).
    """
    stop = _field_start(cell.words)
    kept = list(cell.words[:stop])
    while kept and _is_mark(kept[0]):
        del kept[0]
    while kept and _is_mark(kept[-1]):
        del kept[-1]
    return (LayoutCell(words=tuple(kept)) if kept else None), stop < len(cell.words)
