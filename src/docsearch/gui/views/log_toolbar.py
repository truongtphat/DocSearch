"""The toolbar of the Log tab (M13-T22): day, level, contains, Follow, and the buttons.

Two rows so that everything fits 1280 px: the filters (day, level, the contains box with a 300 ms
debounce, Follow) and the actions (Copy, Open log folder, Save logs for support). The buttons only
call the view model; the save button is hidden when the page has no save action (T23 adds one).
Esc in the contains box clears it at once.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Final

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import LOG_COPY, LOG_OPEN_FOLDER, LOG_SAVE, named
from docsearch.gui.viewmodels.log_vm import LogViewModel

CONTAINS_DEBOUNCE_MS: Final = 300


class SearchBox(QLineEdit):
    """The contains box: Esc is reported (the toolbar clears the box), other keys are the line's."""

    escape_pressed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "search")
        self.setClearButtonEnabled(True)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Esc asks for the box to be cleared; every other key is the line edit's own."""
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)


class LogToolbar(QWidget):
    """The filters and the actions of the Log tab, wired to the view model."""

    def __init__(
        self,
        vm: LogViewModel,
        catalog: Catalog,
        on_save_logs: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._days_shown: tuple[date, ...] | None = None
        self._levels_shown: tuple[str, ...] | None = None
        self._day_label = QLabel(self)
        self._day = QComboBox(self)
        self._level_label = QLabel(self)
        self._level = QComboBox(self)
        self._contains_label = QLabel(self)
        self._contains = SearchBox(self)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(CONTAINS_DEBOUNCE_MS)
        self._follow = QCheckBox(self)
        self._copy = named(QPushButton(self), LOG_COPY)
        self._open_folder = named(QPushButton(self), LOG_OPEN_FOLDER)
        self._save = named(QPushButton(self), LOG_SAVE)
        self._build()
        self._save.setVisible(on_save_logs is not None)
        if on_save_logs is not None:
            self._save.clicked.connect(lambda _checked=False: on_save_logs())
        self.apply_texts()

    def _build(self) -> None:
        self._debounce.timeout.connect(self._apply_contains)
        self._day.currentIndexChanged.connect(self._pick_day)
        self._level.currentIndexChanged.connect(self._pick_level)
        self._contains.textChanged.connect(lambda _text: self._debounce.start())
        self._contains.escape_pressed.connect(self._clear_contains)
        self._follow.toggled.connect(self._vm.set_follow)
        self._copy.clicked.connect(lambda _checked=False: self._copy_entries())
        self._open_folder.clicked.connect(lambda _checked=False: self._vm.open_log_folder())
        filters = QHBoxLayout()
        for widget in (self._day_label, self._day, self._level_label, self._level):
            filters.addWidget(widget)
        filters.addWidget(self._contains_label)
        filters.addWidget(self._contains, 1)
        filters.addWidget(self._follow)
        actions = QHBoxLayout()
        actions.addStretch(1)
        for button in (self._copy, self._open_folder, self._save):
            actions.addWidget(button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(filters)
        layout.addLayout(actions)

    # --- drawing -----------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the day list, the level list and the Follow box as the view model has them."""
        self._redraw_days()
        self._redraw_levels()
        _set_checked_quietly(self._follow, self._vm.follow)

    def _redraw_days(self) -> None:
        days = self._vm.days
        if days != self._days_shown:
            self._days_shown = days
            labels = [self._vm.day_label(day) for day in days]
            _refill(self._day, labels)
        index = days.index(self._vm.day) if self._vm.day in days else -1
        _set_index_quietly(self._day, index)

    def _redraw_levels(self) -> None:
        options = self._vm.level_options()
        levels = tuple(level for level, _label in options)
        if levels != self._levels_shown:
            self._levels_shown = levels
            _refill(self._level, [label for _level, label in options])
        _set_index_quietly(self._level, levels.index(self._vm.level))

    def apply_texts(self) -> None:
        """Set the labels and buttons from the catalog; the lists are drawn again."""
        catalog = self._catalog
        self._day_label.setText(catalog.t("log.label_day"))
        self._level_label.setText(catalog.t("log.label_level"))
        self._contains_label.setText(catalog.t("log.label_contains"))
        self._follow.setText(catalog.t("log.follow"))
        self._copy.setText(catalog.t("log.copy"))
        self._open_folder.setText(catalog.t("log.open_folder"))
        self._save.setText(catalog.t("log.save"))
        self._day.setAccessibleName(catalog.t("log.label_day"))
        self._level.setAccessibleName(catalog.t("log.label_level"))
        self._contains.setAccessibleName(catalog.t("log.label_contains"))
        self._days_shown = None
        self._levels_shown = None
        self.redraw()

    # --- actions -----------------------------------------------------------------------------
    def _pick_day(self, index: int) -> None:
        days = self._vm.days
        if 0 <= index < len(days):
            self._vm.set_day(days[index])

    def _pick_level(self, index: int) -> None:
        options = self._vm.level_options()
        if 0 <= index < len(options):
            self._vm.set_level(options[index][0])

    def _apply_contains(self) -> None:
        self._vm.set_contains(self._contains.text())

    def _clear_contains(self) -> None:
        self._contains.clear()
        self._debounce.stop()
        self._vm.set_contains("")

    def _copy_entries(self) -> None:
        QGuiApplication.clipboard().setText(self._vm.copy_text())


def _refill(combo: QComboBox, labels: list[str]) -> None:
    """Replace the items of ``combo`` without sending its change signals."""
    combo.blockSignals(True)
    combo.clear()
    combo.addItems(labels)
    combo.blockSignals(False)


def _set_index_quietly(combo: QComboBox, index: int) -> None:
    combo.blockSignals(True)
    combo.setCurrentIndex(index)
    combo.blockSignals(False)


def _set_checked_quietly(box: QCheckBox, checked: bool) -> None:
    box.blockSignals(True)
    box.setChecked(checked)
    box.blockSignals(False)
