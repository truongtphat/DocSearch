"""Visible rows of the grouped result list (M8-T12). Pure: no Qt, no index.

The list shows one row per file. An expanded file adds one sub-row per hit it holds, right
under its file row. :class:`GroupedRows` keeps the expanded files in a sorted list with the
number of sub-rows of each, so a visible row maps to its file or hit in O(log n) by bisection.
A file whose page is not loaded has no hit count yet: it is a placeholder and cannot expand.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Callable
from dataclasses import dataclass

# Hits a file holds, or ``None`` while the page that holds the file is not loaded.
HitCount = Callable[[int], int | None]
# Most unit numbers a file row lists before it writes "(+N)".
SHOWN_UNITS = 10


@dataclass(frozen=True, slots=True)
class FileRow:
    """A visible file row."""

    file_index: int


@dataclass(frozen=True, slots=True)
class HitRow:
    """A visible sub-row: the ``hit_index``-th hit of the file."""

    file_index: int
    hit_index: int


GroupRow = FileRow | HitRow


@dataclass(frozen=True, slots=True)
class Toggle:
    """What expanding or collapsing a file changes: ``count`` rows from ``first_row``."""

    first_row: int
    count: int
    inserted: bool


class GroupedRows:
    """Expanded files and the mapping from visible rows to files and hits."""

    def __init__(self, hit_count: HitCount, file_count: int = 0) -> None:
        self._hit_count = hit_count
        self._files = file_count
        self._expanded: list[int] = []  # sorted file indexes that are expanded
        self._counts: list[int] = []  # sub-rows of each expanded file
        self._bases: list[int] = []  # visible row of each expanded file
        self._extra: list[int] = []  # sub-rows up to and including each expanded file

    def reset(self, file_count: int) -> None:
        """A new list of ``file_count`` files; every file is collapsed."""
        if file_count < 0:
            raise ValueError("file_count must not be negative")
        self._files = file_count
        self._expanded.clear()
        self._counts.clear()
        self._bases.clear()
        self._extra.clear()

    def row_count(self) -> int:
        """Visible rows: every file row plus the sub-rows of the expanded files."""
        return self._files + (self._extra[-1] if self._extra else 0)

    def is_expanded(self, file_index: int) -> bool:
        """True when ``file_index`` shows its hits."""
        position = bisect_left(self._expanded, file_index)
        return position < len(self._expanded) and self._expanded[position] == file_index

    def row_of_file(self, file_index: int) -> int:
        """The visible row of the file row of ``file_index``."""
        position = bisect_left(self._expanded, file_index)
        before = self._extra[position - 1] if position > 0 else 0
        return file_index + before

    def row_at(self, row: int) -> GroupRow:
        """What is shown on ``row``. Raises ``IndexError`` outside the visible rows."""
        if not 0 <= row < self.row_count():
            raise IndexError(f"row {row} is outside the {self.row_count()} rows")
        position = bisect_right(self._bases, row) - 1
        before = 0
        if position >= 0:
            offset = row - self._bases[position]
            if offset == 0:
                return FileRow(self._expanded[position])
            if offset <= self._counts[position]:
                return HitRow(self._expanded[position], offset - 1)
            before = self._extra[position]
        return FileRow(row - before)

    def plan_toggle(self, file_index: int) -> Toggle:
        """What :meth:`toggle` would change, without changing anything. A placeholder gives
        ``count == 0``."""
        if self.is_expanded(file_index):
            position = bisect_left(self._expanded, file_index)
            return Toggle(self._bases[position] + 1, self._counts[position], inserted=False)
        hits = self._hit_count(file_index)
        first = self.row_of_file(file_index) + 1
        return Toggle(first, hits or 0, inserted=True)

    def toggle(self, file_index: int) -> Toggle:
        """Expand a collapsed file or collapse an expanded one; returns the rows that changed."""
        plan = self.plan_toggle(file_index)
        if plan.count == 0:
            return plan
        position = bisect_left(self._expanded, file_index)
        if plan.inserted:
            self._expanded.insert(position, file_index)
            self._counts.insert(position, plan.count)
            self._bases.insert(position, 0)
            self._extra.insert(position, 0)
        else:
            del self._expanded[position], self._counts[position]
            del self._bases[position], self._extra[position]
        self._recalculate()
        return plan

    def _recalculate(self) -> None:
        """Visible row and running sub-row total of every expanded file, in order."""
        running = 0
        for position, file_index in enumerate(self._expanded):
            self._bases[position] = file_index + running
            running += self._counts[position]
            self._extra[position] = running


def shown_units(units: tuple[int, ...]) -> tuple[tuple[int, ...], int]:
    """The unit numbers a file row lists (the first ``SHOWN_UNITS``) and how many are left out."""
    return units[:SHOWN_UNITS], max(0, len(units) - SHOWN_UNITS)
