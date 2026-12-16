"""Settings window of the desktop app (M5-T08): a General and an Advanced tab.

General: folders to search, language, notifications. Advanced (behind a warning): scanned-page
mode, scan resolution, files read at once, folders to skip, Rebuild index and Delete index.
Rebuild and Delete ask for confirmation first; rebuild shows its time estimate in the question.
The window forwards every change to ``SettingsViewModel`` and never writes a file itself.
Every visible text comes from the UI text catalog.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.enums import OcrMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.settings_vm import (
    AUTO_PAUSE_CPU_MAX,
    AUTO_PAUSE_CPU_MIN,
    WORKERS_MAX,
    WORKERS_MIN,
    SettingsViewModel,
    describe_estimate,
)
from docsearch.gui.views.agents_page import AgentsPage
from docsearch.gui.widgets.card import Card
from docsearch.services.maintenance import RebuildEstimate

OCR_LABEL_KEYS: dict[OcrMode, str] = {
    OcrMode.INDEX_ONLY: "settings.ocr_index_only",
    OcrMode.INDEX_AND_COPY: "settings.ocr_index_copy",
    OcrMode.ON_DEMAND: "settings.ocr_on_demand",
}
DPI_MIN = 150
DPI_MAX = 400
NIGHTLY_TIME_LENGTH = 5  # "HH:MM"
AGENTS_TAB = "agents"  # the ``start_tab`` value that opens the AI agents tab


class SettingsDialog(QDialog):
    """The settings window; OK applies the changes, Cancel drops them."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        agents: AgentsViewModel | None = None,
        start_tab: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self.setMinimumSize(TOKENS.dialog_min_width, TOKENS.dialog_min_height)
        self._tabs = QTabWidget(self)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._group_cards: list[tuple[Card, str]] = []
        self._build_general()
        self._build_advanced()
        self._agents_page: AgentsPage | None = None
        if agents is not None:
            self._agents_page = self._build_agents(agents)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        ok_button = self._buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setProperty("primary", True)
        self._buttons.accepted.connect(self._on_ok)
        self._buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)
        layout.addWidget(self._message)
        layout.addWidget(self._buttons)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._apply_texts()
        self._reload_folders()
        self._reload_excluded()
        if start_tab == AGENTS_TAB and self._agents_page is not None:
            self._tabs.setCurrentIndex(self._agents_index)

    def done(self, result: int) -> None:
        """Close the window: stop listening to the catalog, then let Qt finish closing."""
        self._unsubscribe()
        if self._agents_page is not None:
            self._agents_page.dispose()
        super().done(result)

    # --- building -----------------------------------------------------------------------
    def _build_general(self) -> None:
        page = QWidget(self)
        self._folders_title = QLabel(page)
        self._folders = QListWidget(page)
        self._folder_add = QPushButton(page)
        self._folder_remove = QPushButton(page)
        self._folder_add.clicked.connect(self._on_add_folder)
        self._folder_remove.clicked.connect(self._on_remove_folder)
        self._language_title = QLabel(page)
        self._language = QComboBox(page)
        for code, name in self._catalog.available():
            self._language.addItem(name, code)
        self._language.currentIndexChanged.connect(self._on_language_changed)
        self._notifications = QCheckBox(page)
        self._notifications.toggled.connect(self._vm.set_notifications)
        self._startup_check = QCheckBox(page)
        self._startup_check.toggled.connect(self._vm.set_startup_check)
        self._watch_folders = QCheckBox(page)
        self._watch_folders.toggled.connect(self._vm.set_watch_folders)
        self._nightly = QCheckBox(page)
        self._nightly.toggled.connect(self._vm.set_nightly_enabled)
        self._nightly_time_title = QLabel(page)
        self._nightly_time = QLineEdit(page)
        self._nightly_time.setMaxLength(NIGHTLY_TIME_LENGTH)
        self._nightly_time.textChanged.connect(self._vm.set_nightly_time)
        self._auto_pause = QCheckBox(page)
        self._auto_pause.toggled.connect(self._vm.set_auto_pause)
        self._auto_pause_cpu_title = QLabel(page)
        self._auto_pause_cpu = QSpinBox(page)
        self._auto_pause_cpu.setRange(AUTO_PAUSE_CPU_MIN, AUTO_PAUSE_CPU_MAX)
        self._auto_pause_cpu.valueChanged.connect(self._vm.set_auto_pause_cpu)
        cards = [
            self._group(
                "settings.group_folders",
                (self._folders_title, self._folders, self._folder_add, self._folder_remove),
            ),
            self._group(
                "settings.group_schedule",
                (
                    self._nightly,
                    self._nightly_time_title,
                    self._nightly_time,
                    self._auto_pause,
                    self._auto_pause_cpu_title,
                    self._auto_pause_cpu,
                ),
            ),
            self._group(
                "settings.group_other",
                (
                    self._language_title,
                    self._language,
                    self._notifications,
                    self._startup_check,
                    self._watch_folders,
                ),
            ),
        ]
        self._tabs.addTab(self._scrolled(cards), "")
        self._general_index = self._tabs.count() - 1

    def _build_advanced(self) -> None:
        page = QWidget(self)
        self._warning = QLabel(page)
        self._warning.setWordWrap(True)
        self._ocr_title = QLabel(page)
        self._ocr_mode = QComboBox(page)
        for mode in OcrMode:
            self._ocr_mode.addItem("", mode)
        self._ocr_mode.currentIndexChanged.connect(self._on_ocr_changed)
        self._dpi_title = QLabel(page)
        self._dpi = QSpinBox(page)
        self._dpi.setRange(DPI_MIN, DPI_MAX)
        self._dpi.valueChanged.connect(self._vm.set_dpi)
        self._workers_title = QLabel(page)
        self._workers = QSpinBox(page)
        self._workers.setRange(WORKERS_MIN, WORKERS_MAX)
        self._workers.valueChanged.connect(self._vm.set_workers)
        self._excluded_title = QLabel(page)
        self._excluded = QListWidget(page)
        self._excluded_add = QPushButton(page)
        self._excluded_remove = QPushButton(page)
        self._excluded_add.clicked.connect(self._on_add_excluded)
        self._excluded_remove.clicked.connect(self._on_remove_excluded)
        self._rebuild = QPushButton(page)
        self._delete = QPushButton(page)
        self._rebuild.clicked.connect(self._on_rebuild)
        self._delete.clicked.connect(self._on_delete)
        cards = [
            self._group(
                "settings.group_ocr",
                (
                    self._warning,
                    self._ocr_title,
                    self._ocr_mode,
                    self._dpi_title,
                    self._dpi,
                    self._workers_title,
                    self._workers,
                ),
            ),
            self._group(
                "settings.group_other",
                (
                    self._excluded_title,
                    self._excluded,
                    self._excluded_add,
                    self._excluded_remove,
                    self._rebuild,
                    self._delete,
                ),
            ),
        ]
        self._tabs.addTab(self._scrolled(cards), "")
        self._advanced_index = self._tabs.count() - 1

    def _build_agents(self, agents: AgentsViewModel) -> AgentsPage:
        """The AI agents tab (M12-T06): it applies at once, so OK and Cancel do not touch it."""
        page = AgentsPage(agents, self._catalog, parent=self)
        self._tabs.addTab(page, "")
        self._agents_index = self._tabs.count() - 1
        return page

    def _group(self, title_key: str, widgets: Sequence[QWidget]) -> Card:
        """A card holding ``widgets`` in order; its title is looked up from ``title_key``."""
        card = Card("", self)
        for widget in widgets:
            card.body().addWidget(widget)
        self._group_cards.append((card, title_key))
        return card

    def _scrolled(self, cards: Sequence[Card]) -> QScrollArea:
        """The cards stacked in one page; the page scrolls when the window is short."""
        body = QWidget(self)
        layout = QVBoxLayout(body)
        for card in cards:
            layout.addWidget(card)
        layout.addStretch(1)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        return scroll

    # --- texts and values ----------------------------------------------------------------
    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("settings.title"))
        self._tabs.setTabText(self._general_index, self._catalog.t("settings.tab_general"))
        self._tabs.setTabText(self._advanced_index, self._catalog.t("settings.tab_advanced"))
        if self._agents_page is not None:
            self._tabs.setTabText(self._agents_index, self._catalog.t("agents.tab"))
        for card, title_key in self._group_cards:
            card.set_title(self._catalog.t(title_key))
        self._folders_title.setText(self._catalog.t("settings.folders"))
        self._folder_add.setText(self._catalog.t("settings.add"))
        self._folder_remove.setText(self._catalog.t("settings.remove"))
        self._language_title.setText(self._catalog.t("settings.language"))
        self._notifications.setText(self._catalog.t("settings.notifications"))
        self._startup_check.setText(self._catalog.t("settings.startup_check"))
        self._watch_folders.setText(self._catalog.t("settings.watch_folders"))
        self._nightly.setText(self._catalog.t("settings.nightly"))
        self._nightly_time_title.setText(self._catalog.t("settings.nightly_time"))
        self._auto_pause.setText(self._catalog.t("settings.auto_pause"))
        self._auto_pause_cpu_title.setText(self._catalog.t("settings.auto_pause_cpu"))
        self._warning.setText(self._catalog.t("settings.advanced_warning"))
        self._ocr_title.setText(self._catalog.t("settings.ocr_mode"))
        for index, mode in enumerate(OcrMode):
            self._ocr_mode.setItemText(index, self._catalog.t(OCR_LABEL_KEYS[mode]))
        self._dpi_title.setText(self._catalog.t("settings.dpi"))
        self._workers_title.setText(self._catalog.t("settings.workers"))
        self._excluded_title.setText(self._catalog.t("settings.excluded"))
        self._excluded_add.setText(self._catalog.t("settings.add"))
        self._excluded_remove.setText(self._catalog.t("settings.remove"))
        self._rebuild.setText(self._catalog.t("settings.rebuild"))
        self._delete.setText(self._catalog.t("settings.delete"))
        self._reload_values()

    def _reload_values(self) -> None:
        self._notifications.setChecked(self._vm.notifications)
        self._startup_check.setChecked(self._vm.startup_check)
        self._watch_folders.setChecked(self._vm.watch_folders)
        self._nightly.setChecked(self._vm.nightly_enabled)
        self._nightly_time.setText(self._vm.nightly_time)
        self._auto_pause.setChecked(self._vm.auto_pause)
        self._auto_pause_cpu.setValue(self._vm.auto_pause_cpu)
        self._dpi.setValue(self._vm.dpi)
        self._workers.setValue(self._vm.workers)
        self._select_data(self._ocr_mode, self._vm.ocr_mode)
        self._select_data(self._language, self._vm.ui_language)

    @staticmethod
    def _select_data(combo: QComboBox, value: object) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _reload_folders(self) -> None:
        self._folders.clear()
        for path in self._vm.roots:
            self._folders.addItem(str(path))

    def _reload_excluded(self) -> None:
        self._excluded.clear()
        self._excluded.addItems(list(self._vm.excluded_folders))

    def _show(self, key: str | None) -> None:
        self._message.setText("" if key is None else self._catalog.t(key))

    # --- handlers ------------------------------------------------------------------------
    def _on_language_changed(self, index: int) -> None:
        code = self._language.itemData(index)
        if isinstance(code, str):
            self._vm.set_ui_language(code)

    def _on_ocr_changed(self, index: int) -> None:
        mode = self._ocr_mode.itemData(index)
        if isinstance(mode, OcrMode):
            self._vm.set_ocr_mode(mode)

    def _on_add_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._catalog.t("settings.choose_title"))
        if not chosen:
            return
        problem = self._vm.add_root(Path(chosen))
        self._reload_folders()
        self._show(problem)

    def _on_remove_folder(self) -> None:
        row = self._folders.currentRow()
        if 0 <= row < len(self._vm.roots):
            self._vm.remove_root(self._vm.roots[row])
            self._reload_folders()

    def _on_add_excluded(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            self._catalog.t("settings.excluded_title"),
            self._catalog.t("settings.excluded_label"),
        )
        if ok and not self._vm.add_excluded(name):
            self._show(None)
        self._reload_excluded()

    def _on_remove_excluded(self) -> None:
        item = self._excluded.currentItem()
        if item is not None:
            self._vm.remove_excluded(item.text())
            self._reload_excluded()

    def _on_ok(self) -> None:
        outcome = self._vm.apply()
        self._show(outcome.error)
        if outcome.error is None:
            self.accept()

    def _on_rebuild(self) -> None:
        self._vm.request_estimate(self._confirm_rebuild)

    def _confirm_rebuild(self, estimate: RebuildEstimate | None) -> None:
        text = self._catalog.t(
            "rebuild.confirm_text", estimate=describe_estimate(estimate, self._catalog)
        )
        answer = QMessageBox.question(
            self,
            self._catalog.t("rebuild.confirm_title"),
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_rebuild(self._after_maintenance("rebuild.done", "rebuild.failed"))

    def _on_delete(self) -> None:
        answer = QMessageBox.question(
            self,
            self._catalog.t("delete.confirm_title"),
            self._catalog.t("delete.confirm_text"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_delete(self._after_maintenance("delete.done", "delete.failed"))

    def _after_maintenance(self, done_key: str, failed_key: str) -> Callable[[bool], None]:
        def show_result(ok: bool) -> None:
            self._show(done_key if ok else failed_key)

        return show_result
