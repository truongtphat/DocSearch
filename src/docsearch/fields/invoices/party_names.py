"""The name of a party (M15-T30, split of parties.py): a name and the lines that wrap below it."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.domain.preview import WordBox
from docsearch.fields.finders.party_lines import is_plausible_name
from docsearch.fields.invoices.context import PageLayout, Reading
from docsearch.fields.invoices.lines import NAME_EDGE, is_name_break
from docsearch.fields.invoices.name_cut import has_open_mark, name_part
from docsearch.fields.invoices.wrap import continuation
from docsearch.fields.layout import LayoutCell
from docsearch.fields.matching import tokens

NAME_CUT: Final = "name_cut"  # another field or an address may follow the name on its line
NAME_WRAPPED: Final = "name_wrapped"  # the name goes on below: the join may be wrong
_OUTSIDE_BRACKETS: Final = re.compile(
    r"\([^()]*\)"
)  # a bracket may hold a figure: "(Phân xưởng 2)"
_MAX_LINE_WORDS: Final = 12  # a name line of a wrapped name is at most this many words


def _name_line(cell: LayoutCell) -> bool:
    """A cell that can go on a name: words only, starting with a letter, no figure, no colon."""
    text = cell.text.strip(NAME_EDGE)
    return (
        bool(text)
        and text[0].isalpha()
        and not any(ch.isdigit() or ch == ":" for ch in _OUTSIDE_BRACKETS.sub("", text))
        and len(text.split()) <= _MAX_LINE_WORDS
        and not is_name_break(text)
    )


def _joined(cells: Sequence[LayoutCell]) -> tuple[str, tuple[WordBox, ...]]:
    words = tuple(word for cell in cells for word in cell.words)
    return " ".join(cell.text for cell in cells), words


def _wraps_clearly(first: LayoutCell, following: LayoutCell) -> bool:
    """True when the next line surely goes on the name: it starts small, or the name ends open."""
    text = first.text.rstrip()
    open_end = tokens(text)[-1:] in (["và"], ["của"], ["cho"], ["tại"]) or text.endswith("-")
    return open_end or following.text[:1].islower()


def name_reading(
    page: PageLayout, field: str, cell: LayoutCell, label_x: float, *, labelled: bool
) -> Reading | None:
    """A name from a cell and the lines that wrap below it; check when the wrap may be wrong."""
    part, cut = name_part(cell)
    if part is None or ":" in part.text or not is_plausible_name(part.text.strip(NAME_EDGE)):
        return None
    xs = (cell.x0, label_x)
    below = [] if cut else continuation(page, cell, xs, _name_line, max_lines=2)
    doubts: tuple[str, ...] = (NAME_CUT,) if cut or has_open_mark(part) else ()
    if below and not _wraps_clearly(cell, below[0]):
        doubts += (NAME_WRAPPED,)
    value, words = _joined([part, *below])
    return Reading(
        name=field,
        value=value.strip(NAME_EDGE),
        raw=value,
        page=page,
        words=words,
        labelled=labelled,
        doubts=doubts,
    )
