"""Main window of the desktop app (M5-T03): the search box, filters, results and status bar.

The morning summary banner (M5-T09) sits above the results and is shown once per dismissal.

The window only draws the view models' state and forwards user actions. Typing starts a search
after ``DEBOUNCE_MS`` without a keystroke (one search per pause, not per key); Enter searches at
once and Down moves into the result list. Every visible text comes from the UI text catalog.
The status bar carries the background line (``StatusBar``, M5-T07) and the file count. The
activity window opens from its Details button.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, QEvent, QModelIndex, QObject, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.enums import FileKind
from docsearch.domain.models import CorpusCounts
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.preview_split import split_results_and_preview
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.views.saved_searches_view import SavedSearchesView
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.activity_window import ActivityWindow
from docsearch.gui.widgets.language_menu import LanguageMenu
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.result_list import HitDelegate, ResultListModel
from docsearch.gui.widgets.status_bar import StatusBar
from docsearch.search.query import SearchMode

# The search starts this long after the last keystroke (the view owns the debounce).
DEBOUNCE_MS = 250
# File counts and the "index incomplete" banner are read this often, off the UI thread.
SUMMARY_MS = 5000
# Match modes in the order of the mode box; the box stores the position, not the mode.
MODES: tuple[SearchMode, ...] = (SearchMode.NORMAL, SearchMode.EXACT, SearchMode.FUZZY)
MODE_KEYS: dict[SearchMode, str] = {
    SearchMode.NORMAL: "mode.normal",
    SearchMode.EXACT: "mode.exact",
    SearchMode.FUZZY: "mode.fuzzy",
}
# Earliest date the date boxes accept; it stands for "any date" (no limit).
DATE_MIN = QDate(1900, 1, 1)


def _qdate_to_day(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


class MainWindow(QMainWindow):
    """Search box, filter bar, banner, result list and status bar."""

    def __init__(
        self,
        search: SearchViewModel,
        shell: ShellViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        preview: PreviewViewModel | None = None,
        actions: ActionsViewModel | None = None,
        saved: SavedSearchesViewModel | None = None,
        activity: ActivityViewModel | None = None,
        problems: ProblemsViewModel | None = None,
        summary: SummaryViewModel | None = None,
        on_problems_opened: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        # Keep strong references to the view models and timers held by this window.
        self._search = search
        self._shell = shell
        self._catalog = catalog
        self._preview_vm = preview
        self._activity_vm = activity
        self._problems_vm = problems
        self._on_problems_opened = on_problems_opened
        self._summary_banner: SummaryBanner | None = None
        self._activity_window: ActivityWindow | None = None
        self._result_actions: ResultActionsView | None = None
        self._saved_view: SavedSearchesView | None = None
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(DEBOUNCE_MS)
        self._debounce.timeout.connect(self._run_now)
        if summary is not None:
            self._summary_banner = SummaryBanner(summary, catalog, self)
        self._build_widgets()
        self._language = LanguageMenu(self.menuBar().addMenu(""), catalog)
        self._list_model = ResultListModel(search.results, self)
        self._list.setModel(self._list_model)
        self._list.setItemDelegate(HitDelegate(self._list_model, catalog, self))
        self._list.selectionModel().currentChanged.connect(self._on_current_changed)
        if actions is not None:
            self._result_actions = ResultActionsView(
                self, self._list, self._list_model, actions, catalog
            )
        if saved is not None:
            self._saved_view = SavedSearchesView(self, saved, search, catalog)
        self._unsubscribers = [search.subscribe(self._redraw), self._activity_bar.dispose]
        catalog.subscribe(self._apply_texts)
        self._shell_timer = _start_timer(self, REFRESH_MS, self._shell.poll)
        self._summary_timer = _start_timer(self, SUMMARY_MS, self._search.refresh_summary)
        self._apply_texts()
        self._redraw()
        self._search.refresh_summary()
        if summary is not None:
            summary.load()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._edit = QLineEdit(self)
        self._edit.textChanged.connect(self._on_text_changed)
        self._edit.returnPressed.connect(self._run_now)
        self._edit.installEventFilter(self)
        self._pdf = QCheckBox(self)
        self._word = QCheckBox(self)
        self._pdf.toggled.connect(self._on_types_changed)
        self._word.toggled.connect(self._on_types_changed)
        self._folder_label = QLabel(self)
        self._folder_button = QPushButton(self)
        self._folder_button.clicked.connect(self._choose_folder)
        self._folder_clear = QPushButton(self)
        self._folder_clear.clicked.connect(self._clear_folder)
        self._from_label = QLabel(self)
        self._from = self._date_box()
        self._to_label = QLabel(self)
        self._to = self._date_box()
        self._mode_label = QLabel(self)
        self._mode = QComboBox(self)
        for _mode in MODES:
            self._mode.addItem("")
        self._mode.currentIndexChanged.connect(self._on_mode_changed)
        self._fuzzy = QCheckBox(self)
        self._fuzzy.toggled.connect(self._on_fuzzy_toggled)
        self._banner = QLabel(self)
        self._banner.setWordWrap(True)
        self._message = QLabel(self)
        self._list = QListView(self)
        self._list.setUniformItemSizes(True)
        self._list.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self._preview: PreviewWidget | None = None
        if self._preview_vm is not None:
            self._preview = PreviewWidget(self._preview_vm, self._catalog, self)
        details = self._open_activity if self._activity_vm and self._problems_vm else None
        self._activity_bar = StatusBar(self._shell, self._catalog, details, self)
        # The background line; tests and the older code read it under this name.
        self._status_label = self._activity_bar.label
        self._searched_label = QLabel(self)
        self.statusBar().addWidget(self._activity_bar, 1)
        self.statusBar().addPermanentWidget(self._searched_label)
        self.setCentralWidget(self._layout_central())

    def _layout_central(self) -> QWidget:
        central = QWidget(self)
        filters = QHBoxLayout()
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
            self._fuzzy,
        ):
            filters.addWidget(widget)
        filters.addStretch(1)
        layout = QVBoxLayout(central)
        layout.addWidget(self._edit)
        layout.addLayout(filters)
        if self._summary_banner is not None:
            layout.addWidget(self._summary_banner)
        layout.addWidget(self._banner)
        layout.addWidget(self._message)
        layout.addWidget(self._results_area(), 1)
        return central

    def _results_area(self) -> QWidget:
        """The result list, with the preview beside it when the app has one (M5-T04)."""
        if self._preview is None:
            return self._list
        return split_results_and_preview(self._list, self._preview)

    def _date_box(self) -> QDateEdit:
        box = QDateEdit(self)
        box.setCalendarPopup(True)
        box.setDisplayFormat("yyyy-MM-dd")
        box.setMinimumDate(DATE_MIN)
        box.setDate(DATE_MIN)
        box.dateChanged.connect(self._on_dates_changed)
        return box

    # --- texts -----------------------------------------------------------------------------
    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._t("app.title"))
        self._edit.setPlaceholderText(self._t("search.placeholder"))
        self._pdf.setText(self._t("kind.pdf"))
        self._word.setText(self._t("kind.docx"))
        self._folder_label.setText(self._t("filter.folder"))
        self._folder_button.setText(self._t("filter.folder_choose"))
        self._folder_clear.setText(self._t("filter.folder_clear"))
        self._from_label.setText(self._t("filter.date_from"))
        self._to_label.setText(self._t("filter.date_to"))
        self._mode_label.setText(self._t("mode.label"))
        for index, mode in enumerate(MODES):
            self._mode.setItemText(index, self._t(MODE_KEYS[mode]))
        self._fuzzy.setText(self._t("fuzzy.label"))
        self._fuzzy.setToolTip(self._t("fuzzy.tip"))
        for box in (self._from, self._to):
            box.setSpecialValueText(self._t("filter.date_any"))
        self._language.apply_texts()
        self._list.viewport().update()
        self._redraw()

    # --- user input ------------------------------------------------------------------------
    def eventFilter(  # noqa: N802 - Qt name
        self, watched: QObject, event: QEvent
    ) -> bool:
        """Down in the search box moves the focus into the result list."""
        if (
            watched is self._edit
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Down.value
        ):
            self._list.setFocus()
            return True
        return super().eventFilter(watched, event)

    def _on_text_changed(self, text: str) -> None:
        self._search.set_query(text)
        self._debounce.start()

    def _run_now(self) -> None:
        self._debounce.stop()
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

    def _on_current_changed(self, current: QModelIndex, previous: QModelIndex) -> None:
        """A result got the focus or was clicked: preview its unit (M5-T04)."""
        del previous  # only the new row matters
        if self._preview_vm is None:
            return
        hit = self._list_model.hit_at(current.row())
        if hit is not None:
            self._preview_vm.show(hit, self._search.query)

    def _on_mode_changed(self, index: int) -> None:
        self._search.set_mode(MODES[index])
        self._run_now()

    def _on_fuzzy_toggled(self, checked: bool) -> None:
        """The spelling checkbox: the view model takes the flag, then the query runs again."""
        self._search.set_fuzzy(checked)
        self._run_now()

    def _choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._t("filter.folder_dialog"))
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
    def _redraw(self) -> None:
        """Redraw everything that depends on the search view model."""
        self._redraw_filters()
        self._redraw_banner()
        self._redraw_message()
        self._redraw_searched(self._search.corpus)

    def _redraw_filters(self) -> None:
        """Show the view model's query, filters and mode. Showing them starts no search."""
        kinds = self._search.types
        self._folder_label.setText(self._folder_text())
        # A rerun of a saved search (M5-T06) changes these from the view model; the signals
        # they would emit (each one starts a search) are blocked, so a rerun searches once.
        with _signals_blocked(
            self._pdf, self._word, self._mode, self._fuzzy, self._edit, self._from, self._to
        ):
            self._pdf.setChecked(FileKind.PDF in kinds)
            self._word.setChecked(bool(kinds & {FileKind.DOCX, FileKind.DOC}))
            self._mode.setCurrentIndex(MODES.index(self._search.mode))
            self._fuzzy.setChecked(self._search.fuzzy)
            if self._edit.text() != self._search.query:
                self._edit.setText(self._search.query)
            _show_day(self._from, self._search.date_from)
            _show_day(self._to, self._search.date_to)

    def _folder_text(self) -> str:
        folder = self._search.folder
        if folder is None:
            return f"{self._t('filter.folder')}: {self._t('filter.folder_any')}"
        return f"{self._t('filter.folder')}: {folder}"

    def _redraw_banner(self) -> None:
        text = self._search.incomplete_banner
        self._banner.setText("" if text is None else text)
        self._banner.setVisible(text is not None)

    def _redraw_message(self) -> None:
        self._message.setText(self._message_text())

    def _message_text(self) -> str:
        error = self._search.error
        if error is not None:
            return self._t(error)
        if self._search.busy:
            return self._t("results.busy")
        if not self._search.query.strip():
            return ""
        if self._search.total == 0:
            return self._t("results.none")
        return self._t(
            "results.summary",
            total=f"{self._search.total:,}",
            seconds=f"{self._search.elapsed:.2f}",
        )

    def _redraw_searched(self, counts: CorpusCounts | None) -> None:
        if counts is None:
            self._searched_label.setText("")
            return
        self._searched_label.setText(
            self._t("status.searched", files=f"{counts.files:,}", pages=f"{counts.pages:,}")
        )

    def _open_activity(self) -> None:
        """Show the activity window (made on the first click); it is not modal."""
        if self._activity_window is None:
            if self._activity_vm is None or self._problems_vm is None:
                return
            self._activity_window = ActivityWindow(
                self._shell, self._activity_vm, self._problems_vm, self._catalog, self
            )
        self._activity_window.show()
        self._activity_window.raise_()
        if self._on_problems_opened is not None:
            self._on_problems_opened()

    # --- teardown --------------------------------------------------------------------------
    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt name
        """Stop listening to the view models; the window can then be dropped."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        if self._activity_window is not None:
            self._activity_window.close()
        if self._preview is not None:
            self._preview.dispose()
        if self._result_actions is not None:
            self._result_actions.dispose()
        if self._saved_view is not None:
            self._saved_view.dispose()
        if self._summary_banner is not None:
            self._summary_banner.dispose()
        self._list_model.close()
        super().closeEvent(event)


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


def _start_timer(parent: QObject, interval: int, action: Callable[[], object]) -> QTimer:
    timer = QTimer(parent)
    timer.setInterval(interval)
    timer.timeout.connect(action)
    timer.start()
    return timer
