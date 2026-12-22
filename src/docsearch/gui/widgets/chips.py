"""Filter chips, a group of them, and page-jump chips (M14-T04, plan section 4.1).

Chip text is ready from the caller except the count, which is appended as ``"Label (n)"``. A
group moves the focus between its chips with the arrow keys; Space and Enter toggle a chip through
the button's own behaviour. ``selection_changed`` is emitted for user clicks only.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from docsearch.gui.widgets.polish import set_properties

_STEP_BY_KEY: dict[int, int] = {int(Qt.Key.Key_Left): -1, int(Qt.Key.Key_Right): 1}


def chip_text(label: str, count: int | None) -> str:
    """``"PDF (12)"`` when there is a count, the bare label otherwise."""
    if count is None:
        return label
    return f"{label} ({count})"


class FilterChip(QPushButton):
    """A checkable chip with a label and an optional count, styled with ``role="chip"``."""

    def __init__(
        self,
        label: str,
        *,
        count: int | None = None,
        checked: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = label
        self._count = count
        self.setCheckable(True)
        set_properties(self, {"role": "chip"})
        self.setChecked(checked)
        self._refresh_text()

    @property
    def label(self) -> str:
        """The label without the count."""
        return self._label

    def set_label(self, label: str) -> None:
        """Another label, for a catalog language change (M14-T08); the count stays."""
        self._label = label
        self._refresh_text()

    def set_count(self, count: int | None) -> None:
        """Show ``count`` after the label; ``None`` hides it."""
        self._count = count
        self._refresh_text()

    def _refresh_text(self) -> None:
        self.setText(chip_text(self._label, self._count))


class ChipGroup(QWidget):
    """A row of :class:`FilterChip` keyed by ``key``; exclusive (one chip) or several."""

    selection_changed = Signal(tuple)

    def __init__(
        self,
        items: Sequence[tuple[str, str]],
        *,
        exclusive: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._exclusive = exclusive
        self._chips: dict[str, FilterChip] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for key, label in items:
            chip = FilterChip(label, parent=self)
            chip.installEventFilter(self)
            chip.clicked.connect(lambda _checked=False, k=key: self._on_clicked(k))
            self._chips[key] = chip
            layout.addWidget(chip)
        self._last = self.selected()

    def set_object_names(self, names: Mapping[str, str]) -> None:
        """Set the object name of each chip whose key is in ``names`` (feature-map tests)."""
        for key, name in names.items():
            chip = self._chips.get(key)
            if chip is not None:
                chip.setObjectName(name)

    def set_labels(self, labels: Mapping[str, str]) -> None:
        """Set the label of each chip named in ``labels`` (M14-T08); counts are kept."""
        for key, label in labels.items():
            chip = self._chips.get(key)
            if chip is not None:
                chip.set_label(label)

    def set_counts(self, counts: Mapping[str, int | None]) -> None:
        """Set the count of each chip named in ``counts``; other keys are left as they are."""
        for key, count in counts.items():
            chip = self._chips.get(key)
            if chip is not None:
                chip.set_count(count)

    def selected(self) -> tuple[str, ...]:
        """The keys of the checked chips, in the order the items were given."""
        return tuple(key for key, chip in self._chips.items() if chip.isChecked())

    def select(self, keys: Iterable[str]) -> None:
        """Check exactly the chips named in ``keys``. Does not emit ``selection_changed``."""
        wanted = tuple(keys)
        if self._exclusive and len(wanted) > 1:
            raise ValueError("an exclusive chip group selects one chip")
        for key, chip in self._chips.items():
            chip.setChecked(key in wanted)
        self._last = self.selected()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt name
        if isinstance(watched, FilterChip) and isinstance(event, QKeyEvent):
            step = _STEP_BY_KEY.get(event.key())
            if event.type() == QEvent.Type.KeyPress and step is not None:
                self._move_focus(watched, step)
                return True
        return super().eventFilter(watched, event)

    def _move_focus(self, current: FilterChip, step: int) -> None:
        chips = list(self._chips.values())
        index = chips.index(current) + step
        target = chips[max(0, min(index, len(chips) - 1))]
        target.setFocus(Qt.FocusReason.OtherFocusReason)

    def _on_clicked(self, key: str) -> None:
        if self._exclusive:
            self._uncheck_others(key)
        current = self.selected()
        if current != self._last:
            self._last = current
            self.selection_changed.emit(current)

    def _uncheck_others(self, key: str) -> None:
        for other_key, chip in self._chips.items():
            if other_key == key:
                chip.setChecked(True)  # a click on the checked chip keeps it checked
            else:
                chip.setChecked(False)


class PageChip(QPushButton):
    """A checkable chip for one page, styled with ``role="page-chip"``; click emits its page."""

    clicked_page = Signal(int)

    def __init__(self, page: int, format: str, *, parent: QWidget | None = None) -> None:
        """``format`` is the caller's text with ``{page}`` in it, e.g. ``"p. {page}"``."""
        super().__init__(format.format(page=page), parent)
        self._page = page
        self.setCheckable(True)
        set_properties(self, {"role": "page-chip"})
        self.clicked.connect(lambda _checked=False: self.clicked_page.emit(self._page))

    @property
    def page(self) -> int:
        """The page this chip jumps to."""
        return self._page

    def set_active(self, active: bool) -> None:
        """Mark the chip as the current page: the ``active`` property and the checked state."""
        set_properties(self, {"active": "true" if active else None})
        self.setChecked(active)
