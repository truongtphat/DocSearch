"""The model of the result list (M5-T03; grouped rows since M8-T12). Qt model only.

The list shows one row per hit (ungrouped) or one row per file (grouped). An expanded file row
is followed by one sub-row per hit. The model reports the rows at once, so the scroll bar is
right from the start; pages load when a row is painted (``entry_at``), never all at once. The
painting is in :mod:`result_delegate`; the arrow and key handling in :mod:`result_list_view`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, QPersistentModelIndex, Qt

from docsearch.domain.models import FileGroup, SearchHit
from docsearch.gui.viewmodels.grouped_rows import GroupedRows, HitRow
from docsearch.gui.viewmodels.result_model import ResultChange, ResultModel

ROW_KIND_ROLE = Qt.ItemDataRole.UserRole + 1
EXPANDED_ROLE = Qt.ItemDataRole.UserRole + 2


class RowKind(StrEnum):
    """What a row shows: a hit (ungrouped), a file (grouped) or a hit under a file (grouped)."""

    HIT = "hit"
    FILE = "file"
    SUB = "sub"


@dataclass(frozen=True, slots=True)
class RowEntry:
    """One visible row. ``hit`` is what the row stands for: the best hit of a file row.

    ``hit`` and ``group`` are ``None`` while the page that holds the row is loading.
    """

    kind: RowKind
    hit: SearchHit | None
    group: FileGroup | None = None
    expanded: bool = False


def _no_groups() -> bool:
    return False


class ResultListModel(QAbstractListModel):
    """Rows of the hits or of the file groups. Reads pages on demand; never loads them all."""

    def __init__(
        self,
        results: ResultModel[SearchHit],
        parent: QObject | None = None,
        *,
        files: ResultModel[FileGroup] | None = None,
        shows_groups: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(parent)
        self._results = results
        self._files = files
        self._shows_groups = _no_groups if shows_groups is None else shows_groups
        self._rows = GroupedRows(self._hit_count_of, 0 if files is None else files.total)
        self._unsubscribers = [results.subscribe(self._on_hits_change)]
        if files is not None:
            self._unsubscribers.append(files.subscribe(self._on_files_change))

    @property
    def grouped(self) -> bool:
        """True when the rows are file rows (the shown results are file groups)."""
        return self._files is not None and self._shows_groups()

    def rowCount(  # noqa: N802 - Qt name
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """Number of visible rows; asking for it loads nothing."""
        if parent is not None and parent.isValid():
            return 0
        return self._rows.row_count() if self.grouped else self._results.row_count()

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        """The file name (accessibility), the row kind and the expanded state of a file row."""
        entry = self.entry_at(index.row())
        if role == ROW_KIND_ROLE:
            return None if entry is None else entry.kind.value
        if role == EXPANDED_ROLE:
            return bool(entry is not None and entry.expanded)
        if role != Qt.ItemDataRole.DisplayRole or entry is None or entry.hit is None:
            return None
        return entry.hit.file_path.name

    def entry_at(self, row: int) -> RowEntry | None:
        """What row ``row`` shows; ``None`` outside the rows. Loads the page of a shown row."""
        if not 0 <= row < self.rowCount():
            return None
        if not self.grouped:
            return RowEntry(RowKind.HIT, self._results.hit_at(row))
        place = self._rows.row_at(row)
        files = self._files
        group = None if files is None else files.hit_at(place.file_index)
        if isinstance(place, HitRow):
            hit = None
            if group is not None and place.hit_index < len(group.hits):
                hit = group.hits[place.hit_index]
            return RowEntry(RowKind.SUB, hit)
        expanded = self._rows.is_expanded(place.file_index)
        best = None if group is None else group.best
        return RowEntry(RowKind.FILE, best, group, expanded)

    def kind_at(self, row: int) -> RowKind | None:
        """The kind of row ``row`` without loading any page (used for row heights)."""
        if not 0 <= row < self.rowCount():
            return None
        if not self.grouped:
            return RowKind.HIT
        return RowKind.SUB if isinstance(self._rows.row_at(row), HitRow) else RowKind.FILE

    def hit_at(self, row: int) -> SearchHit | None:
        """The hit on ``row``: the best hit of a file row, the hit of a sub-row. ``None`` while
        its page loads (the page is requested once)."""
        entry = self.entry_at(row)
        return None if entry is None else entry.hit

    def set_expanded(self, row: int, expanded: bool | None = None) -> bool:
        """Expand (True), collapse (False) or toggle (None) the file of ``row``.

        A sub-row only collapses its file. Returns True when the request was handled, False when
        the row cannot change (no file row, a file whose page is not loaded, a plain hit).
        """
        if not self.grouped:
            return False
        place = self._rows.row_at(row) if 0 <= row < self.rowCount() else None
        if place is None or (isinstance(place, HitRow) and expanded is not False):
            return False
        file_index = place.file_index
        want = not self._rows.is_expanded(file_index) if expanded is None else expanded
        if want == self._rows.is_expanded(file_index):
            return True
        plan = self._rows.plan_toggle(file_index)
        if plan.count == 0:
            return False
        if plan.inserted:
            self.beginInsertRows(QModelIndex(), plan.first_row, plan.first_row + plan.count - 1)
        else:
            self.beginRemoveRows(QModelIndex(), plan.first_row, plan.first_row + plan.count - 1)
        self._rows.toggle(file_index)
        if plan.inserted:
            self.endInsertRows()
        else:
            self.endRemoveRows()
        return True

    def canFetchMore(self, parent: QModelIndex | QPersistentModelIndex) -> bool:  # noqa: N802 - Qt name
        """Always False: the total is known, so the list never grows in steps."""
        return False

    def fetchMore(self, parent: QModelIndex | QPersistentModelIndex) -> None:  # noqa: N802 - Qt name
        """No-op: pages are loaded when rows are painted (see :meth:`hit_at`)."""

    def close(self) -> None:
        """Stop listening to the result models (the view is going away)."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _hit_count_of(self, file_index: int) -> int | None:
        """Hits kept for a file, or ``None`` while its page is not loaded."""
        if self._files is None:
            return None
        group = self._files.hit_at(file_index)
        return None if group is None else len(group.hits)

    def _on_hits_change(self, change: ResultChange) -> None:
        if not self.grouped:
            self._apply(change)

    def _on_files_change(self, change: ResultChange) -> None:
        if not self.grouped:
            return
        if change.reset:
            self.beginResetModel()
            self._rows.reset(len(change.rows))
            self.endResetModel()
        elif len(change.rows) > 0 and self.rowCount() > 0:
            # A page of files arrived: file rows may have moved, so every row is repainted.
            self.dataChanged.emit(self.index(0), self.index(self.rowCount() - 1))

    def _apply(self, change: ResultChange) -> None:
        if change.reset:
            self.beginResetModel()
            self.endResetModel()
        elif len(change.rows) > 0 and self._results.row_count() > 0:
            self.dataChanged.emit(self.index(change.rows.start), self.index(change.rows.stop - 1))
