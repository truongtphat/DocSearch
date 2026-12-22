"""The "Thư mục và lịch quét" section of the settings (M14-T16): folders and schedule.

The folders to search and the folder names to skip, the start-up check, the folder watcher, the
nightly check with its time, and the auto-pause with its CPU limit. Every change goes to the view
model; a removed folder's documents leave the index on Save (M14-T24).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    SETTINGS_AUTO_PAUSE,
    SETTINGS_FOLDER_ADD,
    SETTINGS_FOLDER_REMOVE,
    SETTINGS_NIGHTLY,
    SETTINGS_NIGHTLY_TIME,
    SETTINGS_SKIP_ADD,
    SETTINGS_SKIP_REMOVE,
    SETTINGS_STARTUP_CHECK,
    SETTINGS_WATCH,
    named,
)
from docsearch.gui.viewmodels.settings_vm import (
    AUTO_PAUSE_CPU_MAX,
    AUTO_PAUSE_CPU_MIN,
    SettingsViewModel,
)
from docsearch.gui.views.settings_sections import (
    SettingsSection,
    ShowMessage,
    button_row,
    fit_list_height,
)

NIGHTLY_TIME_LENGTH = 5  # "HH:MM"


class FoldersSection(SettingsSection):
    """Folders to search and to skip, and the schedule of the reading."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        show: ShowMessage,
        on_roots_changed: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(catalog, parent)
        self._vm = vm
        self._show = show
        self._on_roots_changed = on_roots_changed
        self._build_folders_card()
        self._build_schedule_card()
        self.finish_groups()

    # --- building -----------------------------------------------------------------------
    def _build_folders_card(self) -> None:
        self._folders_title = QLabel(self)
        self._folders = QListWidget(self)
        self._folder_add = named(QPushButton(self), SETTINGS_FOLDER_ADD)
        self._folder_remove = named(QPushButton(self), SETTINGS_FOLDER_REMOVE)
        self._folder_add.clicked.connect(self._on_add_folder)
        self._folder_remove.clicked.connect(self._on_remove_folder)
        self._excluded_title = QLabel(self)
        self._excluded = QListWidget(self)
        self._excluded_add = named(QPushButton(self), SETTINGS_SKIP_ADD)
        self._excluded_remove = named(QPushButton(self), SETTINGS_SKIP_REMOVE)
        self._excluded_add.clicked.connect(self._on_add_excluded)
        self._excluded_remove.clicked.connect(self._on_remove_excluded)
        self.add_group(
            "settings.group_folders",
            (
                self._folders_title,
                self._folders,
                button_row(self._folder_add, self._folder_remove),
                self._excluded_title,
                self._excluded,
                button_row(self._excluded_add, self._excluded_remove),
            ),
        )

    def _build_schedule_card(self) -> None:
        self._startup_check = named(QCheckBox(self), SETTINGS_STARTUP_CHECK)
        self._startup_check.toggled.connect(self._vm.set_startup_check)
        self._watch_folders = named(QCheckBox(self), SETTINGS_WATCH)
        self._watch_folders.toggled.connect(self._vm.set_watch_folders)
        self._nightly = named(QCheckBox(self), SETTINGS_NIGHTLY)
        self._nightly.toggled.connect(self._vm.set_nightly_enabled)
        self._nightly_time_title = QLabel(self)
        self._nightly_time = named(QLineEdit(self), SETTINGS_NIGHTLY_TIME)
        self._nightly_time.setMaxLength(NIGHTLY_TIME_LENGTH)
        self._nightly_time.textChanged.connect(self._vm.set_nightly_time)
        self._auto_pause = named(QCheckBox(self), SETTINGS_AUTO_PAUSE)
        self._auto_pause.toggled.connect(self._vm.set_auto_pause)
        self._auto_pause_cpu_title = QLabel(self)
        self._auto_pause_cpu = QSpinBox(self)
        self._auto_pause_cpu.setRange(AUTO_PAUSE_CPU_MIN, AUTO_PAUSE_CPU_MAX)
        self._auto_pause_cpu.valueChanged.connect(self._vm.set_auto_pause_cpu)
        self.add_group(
            "settings.group_schedule",
            (
                self._startup_check,
                self._watch_folders,
                self._nightly,
                self._nightly_time_title,
                self._nightly_time,
                self._auto_pause,
                self._auto_pause_cpu_title,
                self._auto_pause_cpu,
            ),
        )

    # --- texts and values ----------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every text of the section from the catalog (values are not touched)."""
        self.apply_card_titles()
        self._folders_title.setText(self._catalog.t("settings.folders"))
        self._folder_add.setText(self._catalog.t("settings.add"))
        self._folder_remove.setText(self._catalog.t("settings.remove"))
        self._excluded_title.setText(self._catalog.t("settings.excluded"))
        self._excluded_add.setText(self._catalog.t("settings.add"))
        self._excluded_remove.setText(self._catalog.t("settings.remove"))
        self._startup_check.setText(self._catalog.t("settings.startup_check"))
        self._watch_folders.setText(self._catalog.t("settings.watch_folders"))
        self._nightly.setText(self._catalog.t("settings.nightly"))
        self._nightly_time_title.setText(self._catalog.t("settings.nightly_time"))
        self._auto_pause.setText(self._catalog.t("settings.auto_pause"))
        self._auto_pause_cpu_title.setText(self._catalog.t("settings.auto_pause_cpu"))

    def reload_values(self) -> None:
        """Copy the view model's values into the widgets."""
        self._startup_check.setChecked(self._vm.startup_check)
        self._watch_folders.setChecked(self._vm.watch_folders)
        self._nightly.setChecked(self._vm.nightly_enabled)
        self._nightly_time.setText(self._vm.nightly_time)
        self._auto_pause.setChecked(self._vm.auto_pause)
        self._auto_pause_cpu.setValue(self._vm.auto_pause_cpu)

    def reload_folders(self) -> None:
        """Fill the list of folders to search from the view model."""
        self._folders.clear()
        for path in self._vm.roots:
            self._folders.addItem(str(path))
        fit_list_height(self._folders)
        if self._on_roots_changed is not None:
            self._on_roots_changed()

    def reload_excluded(self) -> None:
        """Fill the list of skipped folders from the view model."""
        self._excluded.clear()
        self._excluded.addItems(list(self._vm.excluded_folders))
        fit_list_height(self._excluded)

    # --- handlers ------------------------------------------------------------------------
    def _on_add_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._catalog.t("settings.choose_title"))
        if not chosen:
            return
        problem = self._vm.add_root(Path(chosen))
        self.reload_folders()
        self._show(problem)

    def _on_remove_folder(self) -> None:
        row = self._folders.currentRow()
        if 0 <= row < len(self._vm.roots):
            self._vm.remove_root(self._vm.roots[row])
            self.reload_folders()

    def _on_add_excluded(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            self._catalog.t("settings.excluded_title"),
            self._catalog.t("settings.excluded_label"),
        )
        if ok and not self._vm.add_excluded(name):
            self._show(None)
        self.reload_excluded()

    def _on_remove_excluded(self) -> None:
        item = self._excluded.currentItem()
        if item is not None:
            self._vm.remove_excluded(item.text())
            self.reload_excluded()
