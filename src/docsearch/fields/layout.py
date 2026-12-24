"""Layout of one page from its word boxes (M15-T12): lines and cells.

Pure, no I/O, no logging: the words are document text. Every distance is in word heights, the
median height of the page's words, never in points. A skewed scan is first made level (a slope
measured from its own words), then a word joins the line of its nearest left neighbour when their
vertical centres are within half a word height. A gap between words starts a new cell. The labels
and their values are in ``layout_labels``.
"""

from __future__ import annotations

import dataclasses
import math
import statistics
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.domain.preview import WordBox
from docsearch.text.normalize import to_nfc

LINE_HALF_HEIGHT: float = 0.5
"""Two words continue one line when their vertical centres differ by less than this many word
heights. Lines of normal text are more than one word height apart, so they never merge."""
CELL_GAP: float = 1.5
"""A gap wider than this many word heights starts a new cell (a column gap, a table cell edge)."""


@dataclass(frozen=True, slots=True)
class LayoutLine:
    """The words of one line, left to right.

    Attributes:
        words: The words of the line, left to right.
        unit: The word height of the page in points (its median); ``None`` means the median of
            the line's own words.
    """

    words: tuple[WordBox, ...]
    unit: float | None = None


@dataclass(frozen=True, slots=True)
class LayoutCell:
    """Words of one line that stand together (no wide gap between them), left to right."""

    words: tuple[WordBox, ...]

    @property
    def text(self) -> str:
        """The words joined with single spaces, in NFC."""
        return _text_of(self.words)

    @property
    def x0(self) -> float:
        return min(word.x0 for word in self.words)

    @property
    def y0(self) -> float:
        return min(word.y0 for word in self.words)

    @property
    def x1(self) -> float:
        return max(word.x1 for word in self.words)

    @property
    def y1(self) -> float:
        return max(word.y1 for word in self.words)

    @property
    def confidence(self) -> float | None:
        """The lowest measured confidence of the words; ``None`` when none is measured."""
        measured = [word.confidence for word in self.words if word.confidence is not None]
        return min(measured) if measured else None


def group_lines(words: Sequence[WordBox]) -> tuple[LayoutLine, ...]:
    """The lines of the page, top to bottom. Words with no height or no text are left out."""
    usable = _usable(words)
    if not usable:
        return ()
    unit = _unit(usable)
    groups = _chain_lines(_deskew(usable, unit), unit)
    lines = [
        LayoutLine(words=tuple(sorted((usable[i] for i in group), key=_x0)), unit=unit)
        for group in groups
    ]
    return tuple(sorted(lines, key=lambda line: _mean_yc(line.words)))


def split_cells(line: LayoutLine) -> tuple[LayoutCell, ...]:
    """The cells of a line, left to right: a gap wider than ``CELL_GAP`` word heights starts one."""
    if not line.words:
        return ()
    limit = CELL_GAP * line_unit(line)
    cells: list[list[WordBox]] = []
    right = -math.inf
    for word in sorted(line.words, key=_x0):
        if word.x0 - right > limit:
            cells.append([])
        cells[-1].append(word)
        right = max(right, word.x1)
    return tuple(LayoutCell(words=tuple(cell)) for cell in cells)


def line_unit(line: LayoutLine) -> float:
    """The word height that the distances of ``line`` are measured in."""
    return line.unit if line.unit is not None else _unit(line.words)


# Lines


def _usable(words: Sequence[WordBox]) -> list[WordBox]:
    """Words that can be placed: some height and some text."""
    return [word for word in words if word.y1 > word.y0 and word.text.strip()]


def _unit(words: Sequence[WordBox]) -> float:
    """The median word height: the unit of every distance on the page."""
    return statistics.median(word.y1 - word.y0 for word in words)


def _deskew(words: Sequence[WordBox], unit: float) -> list[WordBox]:
    """The words moved so that a line that rises or falls over the page becomes level.

    The slope is the median slope from each word to its nearest left neighbour on the same line.
    Most such pairs are close together, so a skew of a degree or two shows as one steady slope,
    and a level page gives zero.
    """
    slope = _page_slope(words, unit)
    if slope == 0.0:
        return list(words)
    return [_shifted(word, -slope * _xc(word)) for word in words]


def _page_slope(words: Sequence[WordBox], unit: float) -> float:
    slopes: list[float] = []
    for index, neighbour in enumerate(_Index(words, unit).nearest_left_all()):
        if neighbour is not None:
            left, word = words[neighbour], words[index]
            slopes.append((_yc(word) - _yc(left)) / (_xc(word) - _xc(left)))
    return statistics.median(slopes) if slopes else 0.0


def _shifted(word: WordBox, dy: float) -> WordBox:
    return dataclasses.replace(word, y0=word.y0 + dy, y1=word.y1 + dy)


def _chain_lines(words: Sequence[WordBox], unit: float) -> list[list[int]]:
    """Groups (as indexes of ``words``) of words that continue each other.

    A word joins the group of its nearest left neighbour on its line. Words are visited left to
    right, so a neighbour is always placed before the word that joins it.
    """
    left = _Index(words, unit).nearest_left_all()
    groups: list[list[int]] = []
    group_of: list[int] = [0] * len(words)
    for index in sorted(range(len(words)), key=lambda i: _xc(words[i])):
        neighbour = left[index]
        if neighbour is None:
            groups.append([])
            group_of[index] = len(groups) - 1
        else:
            group_of[index] = group_of[neighbour]
        groups[group_of[index]].append(index)
    return groups


class _Index:
    """Finds the nearest word to the left of a word on its line, without comparing all pairs.

    Words are sorted by vertical centre; a neighbour on the same line has its centre within half
    a word height, so each search reads only that narrow band.
    """

    def __init__(self, words: Sequence[WordBox], unit: float) -> None:
        self._words = words
        self._unit = unit
        self._order = sorted(range(len(words)), key=lambda i: _yc(words[i]))
        self._keys = [_yc(words[i]) for i in self._order]

    def nearest_left_all(self) -> list[int | None]:
        return [self._nearest_left(index) for index in range(len(self._words))]

    def _nearest_left(self, index: int) -> int | None:
        word = self._words[index]
        centre = _yc(word)
        reach = LINE_HALF_HEIGHT * self._unit
        lo = bisect_left(self._keys, centre - reach)
        hi = bisect_right(self._keys, centre + reach)
        best: int | None = None
        for other in self._order[lo:hi]:
            if _continues(self._words[other], word, self._unit) and (
                best is None or _xc(self._words[other]) > _xc(self._words[best])
            ):
                best = other
        return best


def _continues(left: WordBox, word: WordBox, unit: float) -> bool:
    """True when ``word`` continues the line of ``left``: it lies to the right, and its vertical
    centre is within half a word height of the neighbour's."""
    if _xc(word) <= _xc(left):
        return False
    return abs(_yc(word) - _yc(left)) < LINE_HALF_HEIGHT * unit


def _mean_yc(words: Sequence[WordBox]) -> float:
    return sum(_yc(word) for word in words) / len(words)


def _text_of(words: Sequence[WordBox]) -> str:
    return " ".join(to_nfc(word.text) for word in words)


def _x0(word: WordBox) -> float:
    return word.x0


def _xc(word: WordBox) -> float:
    return (word.x0 + word.x1) / 2


def _yc(word: WordBox) -> float:
    return (word.y0 + word.y1) / 2
