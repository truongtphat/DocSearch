"""The General section of the settings (M5-T08, moved out of the dialog in M14-T05).

Folders to search, the schedule (nightly check, auto-pause), the window language, desktop
notifications, the start-up check, the watched folders and the global shortcut (M14-T12). Every
change goes to the view model.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QWidget,
)

from docsearch.common.hotkey_text import WIN_TEXT
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import (
    AUTO_PAUSE_CPU_MAX,
    AUTO_PAUSE_CPU_MIN,
    SettingsViewModel,
)
from docsearch.gui.views.settings_sections import SettingsSection, ShowMessage, select_data

NIGHTLY_TIME_LENGTH = 5  # "HH:MM"
QT_META_PREFIX = "Meta+"  # Qt's name for the Windows key in the portable text


def sequence_to_text(sequence: QKeySequence) -> str:
    """The shortcut text of a recorded key sequence: ``Ctrl+Alt+F``, the Windows key as ``Win``.

    A sequence with more than one chord (it contains ", ") keeps its commas, so the view model
    refuses it as not a usable shortcut.
    """
    text = sequence.toString(QKeySequence.SequenceFormat.PortableText)
    return text.replace(QT_META_PREFIX, WIN_TEXT + "+")


def text_to_sequence(text: str) -> QKeySequence:
    """The key sequence that shows ``text`` in the shortcut box (the inverse of the above)."""
    return QKeySequence(text.replace(WIN_TEXT + "+", QT_META_PREFIX))


class GeneralSection(SettingsSection):
    """Folders, schedule, language and notifications."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        show: ShowMessage,
    ) -> None:
        super().__init__(catalog, parent)
        self._vm = vm
        self._show = show
        self._build_folders_card()
        self._build_schedule_card()
        self._build_other_card()
        self.finish_groups()

    # --- building -----------------------------------------------------------------------
    def _build_folders_card(self) -> None:
        self._folders_title = QLabel(self)
        self._folders = QListWidget(self)
        self._folder_add = QPushButton(self)
        self._folder_remove = QPushButton(self)
        self._folder_add.clicked.connect(self._on_add_folder)
        self._folder_remove.clicked.connect(self._on_remove_folder)
        self.add_group(
            "settings.group_folders",
            (self._folders_title, self._folders, self._folder_add, self._folder_remove),
        )

    def _build_schedule_card(self) -> None:
        self._nightly = QCheckBox(self)
        self._nightly.toggled.connect(self._vm.set_nightly_enabled)
        self._nightly_time_title = QLabel(self)
        self._nightly_time = QLineEdit(self)
        self._nightly_time.setMaxLength(NIGHTLY_TIME_LENGTH)
        self._nightly_time.textChanged.connect(self._vm.set_nightly_time)
        self._auto_pause = QCheckBox(self)
        self._auto_pause.toggled.connect(self._vm.set_auto_pause)
        self._auto_pause_cpu_title = QLabel(self)
        self._auto_pause_cpu = QSpinBox(self)
        self._auto_pause_cpu.setRange(AUTO_PAUSE_CPU_MIN, AUTO_PAUSE_CPU_MAX)
        self._auto_pause_cpu.valueChanged.connect(self._vm.set_auto_pause_cpu)
        self.add_group(
            "settings.group_schedule",
            (
                self._nightly,
                self._nightly_time_title,
                self._nightly_time,
                self._auto_pause,
                self._auto_pause_cpu_title,
                self._auto_pause_cpu,
            ),
        )

    def _build_other_card(self) -> None:
        self._language_title = QLabel(self)
        self._language = QComboBox(self)
        for code, name in self._catalog.available():
            self._language.addItem(name, code)
        self._language.currentIndexChanged.connect(self._on_language_changed)
        self._notifications = QCheckBox(self)
        self._notifications.toggled.connect(self._vm.set_notifications)
        self._startup_check = QCheckBox(self)
        self._startup_check.toggled.connect(self._vm.set_startup_check)
        self._watch_folders = QCheckBox(self)
        self._watch_folders.toggled.connect(self._vm.set_watch_folders)
        self._hotkey_title = QLabel(self)
        self._hotkey = QKeySequenceEdit(self)
        self._hotkey.setMaximumSequenceLength(1)
        self._hotkey.keySequenceChanged.connect(self._on_hotkey_changed)
        self._hotkey_clear = QPushButton(self)
        self._hotkey_clear.clicked.connect(self._on_hotkey_clear)
        self._hotkey_hint = QLabel(self)
        self.add_group(
            "settings.group_other",
            (
                self._language_title,
                self._language,
                self._notifications,
                self._startup_check,
                self._watch_folders,
                self._hotkey_title,
                self._hotkey,
                self._hotkey_clear,
                self._hotkey_hint,
            ),
        )

    # --- texts and values ----------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every text of the section from the catalog (values are not touched)."""
        self.apply_card_titles()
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
        self._hotkey_title.setText(self._catalog.t("settings.hotkey"))
        self._hotkey_clear.setText(self._catalog.t("settings.hotkey_clear"))
        self._refresh_hotkey_hint()

    def reload_values(self) -> None:
        """Copy the view model's values into the widgets."""
        self._notifications.setChecked(self._vm.notifications)
        self._startup_check.setChecked(self._vm.startup_check)
        self._watch_folders.setChecked(self._vm.watch_folders)
        self._nightly.setChecked(self._vm.nightly_enabled)
        self._nightly_time.setText(self._vm.nightly_time)
        self._auto_pause.setChecked(self._vm.auto_pause)
        self._auto_pause_cpu.setValue(self._vm.auto_pause_cpu)
        select_data(self._language, self._vm.ui_language)
        self._hotkey.setKeySequence(text_to_sequence(self._vm.hotkey))
        self._refresh_hotkey_hint()

    def reload_folders(self) -> None:
        """Fill the list of folders to search from the view model."""
        self._folders.clear()
        for path in self._vm.roots:
            self._folders.addItem(str(path))

    # --- handlers ------------------------------------------------------------------------
    def _on_language_changed(self, index: int) -> None:
        code = self._language.itemData(index)
        if isinstance(code, str):
            self._vm.set_ui_language(code)

    def _on_hotkey_changed(self, sequence: QKeySequence) -> None:
        self._vm.set_hotkey(sequence_to_text(sequence))
        self._refresh_hotkey_hint()

    def _on_hotkey_clear(self) -> None:
        self._hotkey.setKeySequence(QKeySequence())
        self._vm.set_hotkey("")
        self._refresh_hotkey_hint()

    def _refresh_hotkey_hint(self) -> None:
        """Show the "no shortcut" hint when none is set; nothing otherwise."""
        self._hotkey_hint.setText(
            "" if self._vm.hotkey else self._catalog.t("settings.hotkey_none")
        )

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
