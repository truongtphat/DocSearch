"""The filter row of the search page (M5-T03; its own module since M8-T04).

The boxes: types (PDF, Word), folder, modified dates, match mode and spelling. Export and Save
sit at the right end as tool buttons. Showing the view model's filters starts no search; a change
made by the user runs the search at once (filters re-run at once). Every visible text comes from
the catalog.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.enums import FileKind
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.search.query import SearchMode

# Match modes in the order of the mode box; the box stores the position, not the mode.
MODES: tuple[SearchMode, ...] = (SearchMode.NORMAL, SearchMode.EXACT, SearchMode.FUZZY)
MODE_KEYS: dict[SearchMode, str] = {
    SearchMode.NORMAL: "mode.normal",
    SearchMode.EXACT: "mode.exact",
    SearchMode.FUZZY: "mode.fuzzy",
}
# Width of a date box and of the mode box, in pixels and characters: the row fits 1280 px.
DATE_BOX_MIN_PX = 120
MODE_BOX_CHARS = 12
# Narrowest the folder label is kept; a longer path is clipped, not allowed to widen the window.
FOLDER_LABEL_MIN_PX = 160
# Earliest date the date boxes accept; it stands for "any date" (no limit).
DATE_MIN = QDate(1900, 1, 1)


def _qdate_to_day(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


def _muted_label(parent: QWidget) -> QLabel:
    """A label of the filter row; the stylesheet draws it in the muted colour (M8-T05)."""
    label = QLabel(parent)
    label.setProperty("role", "muted")
    return label


def _tool_button(parent: QWidget, action: QAction) -> QToolButton:
    button = QToolButton(parent)
    button.setDefaultAction(action)
    return button


class FilterBar(QWidget):
    """The filter boxes, then the trailing action buttons at the right end."""

    def __init__(
        self,
        search: SearchViewModel,
        catalog: Catalog,
        host: QMainWindow,
        parent: QWidget | None = None,
        *,
        trailing: Sequence[QAction] = (),
    ) -> None:
        super().__init__(parent)
        # Keep a strong reference to the view model; the folder dialog belongs to the host.
        self._search = search
        self._catalog = catalog
        self._host = host
        self._build_widgets()
        self._build_row(trailing)
        catalog.subscribe(self.apply_texts)
        self.apply_texts()
        self.redraw()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._pdf = QCheckBox(self)
        self._word = QCheckBox(self)
        self._pdf.toggled.connect(self._on_types_changed)
        self._word.toggled.connect(self._on_types_changed)
        self._folder_label = _muted_label(self)
        # A long folder path must not widen the window: the label keeps this much width and
        # clips the rest (the full text is in its tooltip).
        self._folder_label.setMinimumWidth(FOLDER_LABEL_MIN_PX)
        self._folder_button = QPushButton(self)
        self._folder_button.clicked.connect(self._choose_folder)
        self._folder_clear = QPushButton(self)
        self._folder_clear.clicked.connect(self._clear_folder)
        self._from_label = _muted_label(self)
        self._from = self._date_box()
        self._to_label = _muted_label(self)
        self._to = self._date_box()
        self._mode_label = _muted_label(self)
        self._mode = QComboBox(self)
        # The box is as wide as MODE_BOX_CHARS characters, not its longest mode name (fits 1280 px).
        self._mode.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self._mode.setMinimumContentsLength(MODE_BOX_CHARS)
        for _mode in MODES:
            self._mode.addItem("")
        self._mode.currentIndexChanged.connect(self._on_mode_changed)
        self._fuzzy = QCheckBox(self)
        self._fuzzy.toggled.connect(self._on_fuzzy_toggled)
        self._group = QCheckBox(self)
        self._group.toggled.connect(self._on_group_toggled)

    def _build_row(self, trailing: Sequence[QAction]) -> None:
        """Two lines, so the row fits a 1280 px window: types, folder, dates and match mode on
        the first; spelling, grouping and the trailing actions on the second (M8-T12)."""
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        first = QHBoxLayout()
        for widget in (
            self._pdf,
            self._word,
            self._folder_label,
            self._folder_button,
            self._folder_clear,
            self._from_label,
            self._from,
            self._to_label,
            self._to,
            self._mode_label,
            self._mode,
        ):
            first.addWidget(widget)
        first.addStretch(1)
        second = QHBoxLayout()
        for widget in (self._fuzzy, self._group):
            second.addWidget(widget)
        second.addStretch(1)
        for action in trailing:
            second.addWidget(_tool_button(self, action))
        column.addLayout(first)
        column.addLayout(second)

    def _date_box(self) -> QDateEdit:
        box = QDateEdit(self)
        box.setCalendarPopup(True)
        box.setDisplayFormat("yyyy-MM-dd")
        box.setMinimumDate(DATE_MIN)
        box.setDate(DATE_MIN)
        box.setMinimumWidth(DATE_BOX_MIN_PX)
        box.dateChanged.connect(self._on_dates_changed)
        return box

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the labels, the mode names and the "any date" texts in the catalog's language."""
        self._pdf.setText(self._catalog.t("kind.pdf"))
        self._word.setText(self._catalog.t("kind.docx"))
        self._folder_button.setText(self._catalog.t("filter.folder_choose"))
        self._folder_clear.setText(self._catalog.t("filter.folder_clear"))
        self._from_label.setText(self._catalog.t("filter.date_from"))
        self._to_label.setText(self._catalog.t("filter.date_to"))
        self._mode_label.setText(self._catalog.t("mode.label"))
        for index, mode in enumerate(MODES):
            self._mode.setItemText(index, self._catalog.t(MODE_KEYS[mode]))
        self._fuzzy.setText(self._catalog.t("fuzzy.label"))
        self._fuzzy.setToolTip(self._catalog.t("fuzzy.tip"))
        self._group.setText(self._catalog.t("filter.group_by_file"))
        for box in (self._from, self._to):
            box.setSpecialValueText(self._catalog.t("filter.date_any"))
        self.redraw()

    # --- user input ------------------------------------------------------------------------
    def _run_now(self) -> None:
        self._search.run()

    def _on_types_changed(self) -> None:
        kinds: list[FileKind] = []
        if self._pdf.isChecked():
            kinds.append(FileKind.PDF)
        if self._word.isChecked():
            kinds.extend((FileKind.DOCX, FileKind.DOC))
        self._search.set_types(kinds)
        self._run_now()

    def _on_dates_changed(self) -> None:
        self._search.set_dates(self._day_of(self._from), self._day_of(self._to))
        self._run_now()

    def _on_mode_changed(self, index: int) -> None:
        self._search.set_mode(MODES[index])
        self._run_now()

    def _on_fuzzy_toggled(self, checked: bool) -> None:
        """The spelling checkbox: the view model takes the flag, then the query runs again."""
        self._search.set_fuzzy(checked)
        self._run_now()

    def _on_group_toggled(self, checked: bool) -> None:
        """Group by file: the view model remembers the choice; the search runs again (M8-T12)."""
        self._search.set_grouped(checked)
        self._run_now()

    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self._host, self._catalog.t("filter.folder_dialog")
        )
        if chosen:
            self._search.set_folder(Path(chosen))
            self._run_now()

    def _clear_folder(self) -> None:
        self._search.set_folder(None)
        self._run_now()

    @staticmethod
    def _day_of(box: QDateEdit) -> date | None:
        value = box.date()
        return None if value == box.minimumDate() else _qdate_to_day(value)

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the view model's filters and mode. Showing them starts no search."""
        kinds = self._search.types
        self._folder_label.setText(self._folder_text())
        self._folder_label.setToolTip(self._folder_text())
        # A rerun of a saved search (M5-T06) changes these from the view model; the signals
        # they would emit (each one starts a search) are blocked, so a rerun searches once.
        with _signals_blocked(
            self._pdf, self._word, self._mode, self._fuzzy, self._group, self._from, self._to
        ):
            self._group.setChecked(self._search.grouped)
            self._pdf.setChecked(FileKind.PDF in kinds)
            self._word.setChecked(bool(kinds & {FileKind.DOCX, FileKind.DOC}))
            self._mode.setCurrentIndex(MODES.index(self._search.mode))
            self._fuzzy.setChecked(self._search.fuzzy)
            _show_day(self._from, self._search.date_from)
            _show_day(self._to, self._search.date_to)

    def _folder_text(self) -> str:
        folder = self._search.folder
        label = self._catalog.t("filter.folder")
        if folder is None:
            return f"{label}: {self._catalog.t('filter.folder_any')}"
        return f"{label}: {folder}"


@contextmanager
def _signals_blocked(*widgets: QObject) -> Iterator[None]:
    """Block the signals of ``widgets`` inside the block; each one gets its old state back."""
    previous = [widget.blockSignals(True) for widget in widgets]
    try:
        yield
    finally:
        for widget, was_blocked in zip(widgets, previous, strict=True):
            widget.blockSignals(was_blocked)


def _show_day(box: QDateEdit, value: date | None) -> None:
    """Show ``value`` in a date box; the minimum date stands for "any" (no limit)."""
    box.setDate(DATE_MIN if value is None else QDate(value.year, value.month, value.day))
