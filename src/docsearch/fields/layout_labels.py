"""Labels and their values on one page (M15-T12): the value beside a label, or below it.

A label is found inside one cell (see ``finders/labels``: same rules, same tolerance). Its value is:

1. beside: the rest of the label's cell, up to the next label found in that cell;
2. else the next cell on the line, unless that cell starts with a label;
3. else below: the first cell that overlaps the label's cell horizontally, in the lines below
   within ``BELOW_MAX`` word heights. A label that starts that cell means no value.

A label directly followed by another label in its cell has nothing beside it. Nothing is guessed:
a label without a value gives no result. Pure, no I/O, no logging of text.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.domain.preview import WordBox
from docsearch.fields.finders.base import Line
from docsearch.fields.finders.labels import LabelPlace, ends_cleanly, is_run, one_per_place
from docsearch.fields.layout import LayoutCell, LayoutLine, group_lines, line_unit, split_cells
from docsearch.fields.matching import phrase_hits, starts_with_any, tokens
from docsearch.text.normalize import to_nfc

BELOW_MAX: float = 3.0
"""The value below a label lies at most this many word heights under the label's cell."""
SEPARATORS: str = " \t:."
"""Between a label and its value: white space and the stops the label finder also skips."""
BRACKET_SPACE: str = " \t"
"""White space allowed between a label and a bracketed part that belongs to it."""


@dataclass(frozen=True, slots=True)
class LabelledValue:
    """A label found on the page and the cell that holds its value.

    Attributes:
        label: The label as the caller wrote it.
        cell: The cell of the value: the words after the label in its cell (up to the next
            label there), or another whole cell.
        below: True when the value is in a line below the label.
    """

    label: str
    cell: LayoutCell
    below: bool


@dataclass(frozen=True, slots=True)
class LabelOnPage:
    """A label found on the page with the cell that holds it and the value it introduces.

    Attributes:
        label: The label as the caller wrote it.
        cell: The cell that holds the label (the label may share it with other words).
        value: The value of the label (see ``LabelledValue``), or None when it has none.
    """

    label: str
    cell: LayoutCell
    value: LabelledValue | None


def labels_on_page(
    words: Sequence[WordBox], labels: Sequence[str], *, exact: bool = False
) -> tuple[LabelOnPage, ...]:
    """Every label found on the page, line by line, cell by cell, with its value (if any).

    The same search as ``values_of``; a caller that needs where a label stands uses this. With
    ``exact`` a label must be spelt as printed (its words stand in the cell one after another): a
    text layer has no OCR damage, so "Cộng" is no label in "Tổng tiền hàng".
    """
    if not labels:
        return ()
    lines = group_lines(words)
    found: list[LabelOnPage] = []
    for index in range(len(lines)):
        found.extend(_line_labels(lines, index, labels, exact=exact))
    return tuple(found)


def values_of(words: Sequence[WordBox], labels: Sequence[str]) -> tuple[LabelledValue, ...]:
    """The value of each label found on the page, line by line, cell by cell.

    A short label also matches at the start of a longer one: ``Số`` in ``Số tài khoản: …``. So a
    caller passes the longer label as well; where two labels overlap, the longer one wins.
    """
    return tuple(item.value for item in labels_on_page(words, labels) if item.value is not None)


def _line_labels(
    lines: Sequence[LayoutLine], index: int, labels: Sequence[str], *, exact: bool
) -> list[LabelOnPage]:
    cells = split_cells(lines[index])
    found: list[LabelOnPage] = []
    for cell_index, cell in enumerate(cells):
        places = _label_places(cell_index, cell.text, labels, exact=exact)
        for place_no, place in enumerate(places):
            following = places[place_no + 1].start if place_no + 1 < len(places) else None
            value = _value_of(lines, index, cells, place, labels, following=following)
            found.append(LabelOnPage(place.label, cell, value))
    return found


def _label_places(
    cell_index: int, text: str, labels: Sequence[str], *, exact: bool = False
) -> list[LabelPlace]:
    """The labels of one cell, longest first where they overlap, in order of their place."""
    line = Line(start=0, text=text)
    have = tokens(text) if exact else []
    found: list[LabelPlace] = []
    for label, start, end in phrase_hits(text, labels):
        closed = _closed_end(text, start, end)
        if not (ends_cleanly(line, closed) and is_run(text[start:end])):
            continue
        if exact and not _spelt_as_printed(tokens(label), have):
            continue
        found.append(LabelPlace(label, start, _bracket_end(text, closed), cell_index))
    return one_per_place(found)


def _spelt_as_printed(want: list[str], have: list[str]) -> bool:
    """True when the label's words stand in the cell one after another, as printed."""
    return any(have[i : i + len(want)] == want for i in range(len(have) - len(want) + 1))


def _closed_end(text: str, start: int, end: int) -> int:
    """The end of a label that opens a bracket it does not close ("Số (No" of "Số (No.):"): the
    rest of the bracket belongs to the label, unless a colon or a figure stands in it."""
    inside = text[start:end]
    if inside.count("(") <= inside.count(")"):
        return end
    close = text.find(")", end)
    rest = text[end:close] if close != -1 else ":"
    return end if any(ch == ":" or ch.isdigit() for ch in rest) else close + 1


def _bracket_end(text: str, end: int) -> int:
    """The end of the bracketed parts right after a label, as in "Mã số thuế (Tax code):" or
    "Ký hiệu mẫu số (hóa đơn) (Form No):"."""
    pos = _skip(text, end, BRACKET_SPACE)
    if pos < len(text) and text[pos] == "(":
        close = text.find(")", pos)
        if close != -1:
            return _bracket_end(text, close + 1)
    return end


def _skip(text: str, pos: int, chars: str) -> int:
    while pos < len(text) and text[pos] in chars:
        pos += 1
    return pos


def _value_of(
    lines: Sequence[LayoutLine],
    index: int,
    cells: Sequence[LayoutCell],
    place: LabelPlace,
    labels: Sequence[str],
    *,
    following: int | None,
) -> LabelledValue | None:
    """The value beside the label, else the next cell, else below it (see the module rules)."""
    cell = cells[place.index]
    rest = _value_words(cell, place.end, following)
    if rest:
        return LabelledValue(place.label, LayoutCell(words=rest), below=False)
    nxt = place.index + 1
    if following is None and nxt < len(cells) and _is_value(cells[nxt], labels):
        return LabelledValue(place.label, cells[nxt], below=False)
    return _below_value(lines, index, cell, place.label, labels)


def _value_words(cell: LayoutCell, end: int, following: int | None) -> tuple[WordBox, ...]:
    """The words of the cell after the label, that end after its separators and start before the
    next label of the cell (``following``, an offset in the cell text)."""
    start = _skip(cell.text, end, SEPARATORS)
    stop_at = len(cell.text) if following is None else following
    kept: list[WordBox] = []
    offset = 0
    for word in cell.words:
        width = len(to_nfc(word.text))
        if offset + width > start and offset < stop_at:
            kept.append(word)
        offset += width + 1
    return tuple(kept)


def _is_value(cell: LayoutCell, labels: Sequence[str]) -> bool:
    """A cell is a value unless it starts with one of the labels."""
    return not starts_with_any(cell.text, tuple(labels))


def _below_value(
    lines: Sequence[LayoutLine],
    index: int,
    cell: LayoutCell,
    label: str,
    labels: Sequence[str],
) -> LabelledValue | None:
    """The first cell below that overlaps the label's cell, within ``BELOW_MAX`` word heights.

    Lines are looked at one after the other; a line with no overlapping cell is passed over, so a
    column beside the label does not hide the value. The distance is measured to that cell. A cell
    that starts with a label, or one too far down, ends the search with no value.
    """
    limit = BELOW_MAX * line_unit(lines[index])
    for line in lines[index + 1 :]:
        if min(word.y0 for word in line.words) - cell.y1 > limit:
            return None
        target = _most_overlapping(split_cells(line), cell)
        if target is None:
            continue
        if target.y0 - cell.y1 > limit or not _is_value(target, labels):
            return None
        return LabelledValue(label, target, below=True)
    return None


def _most_overlapping(cells: Sequence[LayoutCell], cell: LayoutCell) -> LayoutCell | None:
    """The cell with the widest horizontal overlap with ``cell``; ``None`` when none overlaps."""
    best: LayoutCell | None = None
    best_overlap = 0.0
    for other in cells:
        overlap = min(other.x1, cell.x1) - max(other.x0, cell.x0)
        if overlap > best_overlap:
            best, best_overlap = other, overlap
    return best
