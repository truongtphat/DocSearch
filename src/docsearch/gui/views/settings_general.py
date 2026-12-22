"""The General section of the settings (M5-T08; M14-T16 "Chung").

The window language, the colour theme (applied on Save, M14-T16), desktop notifications and the
global shortcut (M14-T12). Every change goes to the view model.
"""

from __future__ import annotations

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QCheckBox, QComboBox, QKeySequenceEdit, QLabel, QPushButton, QWidget

from docsearch.common.hotkey_text import WIN_TEXT
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    SETTINGS_HOTKEY,
    SETTINGS_HOTKEY_CLEAR,
    SETTINGS_LANGUAGE,
    SETTINGS_NOTIFICATIONS,
    SETTINGS_THEME,
    named,
)
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_folders import NIGHTLY_TIME_LENGTH
from docsearch.gui.views.settings_sections import (
    SettingsSection,
    ShowMessage,
    button_row,
    select_data,
)

QT_META_PREFIX = "Meta+"  # Qt's name for the Windows key in the portable text
# The theme choices in the order they are offered; the value is the ``theme`` setting.
THEME_CHOICES: tuple[tuple[str, str], ...] = (
    ("system", "settings.theme_system"),
    ("light", "settings.theme_light"),
    ("dark", "settings.theme_dark"),
)

__all__ = [
    "NIGHTLY_TIME_LENGTH",
    "THEME_CHOICES",
    "GeneralSection",
    "sequence_to_text",
    "text_to_sequence",
]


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
    """Language, theme, notifications and the global shortcut."""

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
        self._build_card()
        self.finish_groups()

    # --- building -----------------------------------------------------------------------
    def _build_card(self) -> None:
        self._language_title = QLabel(self)
        self._language = named(QComboBox(self), SETTINGS_LANGUAGE)
        for code, name in self._catalog.available():
            self._language.addItem(name, code)
        self._language.currentIndexChanged.connect(self._on_language_changed)
        self._theme_title = QLabel(self)
        self._theme = named(QComboBox(self), SETTINGS_THEME)
        for value, _key in THEME_CHOICES:
            self._theme.addItem("", value)
        self._theme.currentIndexChanged.connect(self._on_theme_changed)
        self._notifications = named(QCheckBox(self), SETTINGS_NOTIFICATIONS)
        self._notifications.toggled.connect(self._vm.set_notifications)
        self._hotkey_title = QLabel(self)
        self._hotkey = named(QKeySequenceEdit(self), SETTINGS_HOTKEY)
        self._hotkey.setMaximumSequenceLength(1)
        self._hotkey.keySequenceChanged.connect(self._on_hotkey_changed)
        self._hotkey_clear = named(QPushButton(self), SETTINGS_HOTKEY_CLEAR)
        self._hotkey_clear.clicked.connect(self._on_hotkey_clear)
        self._hotkey_hint = QLabel(self)
        self.add_group(
            "settings.group_general",
            (
                self._language_title,
                self._language,
                self._theme_title,
                self._theme,
                self._notifications,
                self._hotkey_title,
                self._hotkey,
                button_row(self._hotkey_clear),
                self._hotkey_hint,
            ),
        )

    # --- texts and values ----------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every text of the section from the catalog (values are not touched)."""
        self.apply_card_titles()
        self._language_title.setText(self._catalog.t("settings.language"))
        self._theme_title.setText(self._catalog.t("settings.theme"))
        for index, (_value, key) in enumerate(THEME_CHOICES):
            self._theme.setItemText(index, self._catalog.t(key))
        self._notifications.setText(self._catalog.t("settings.notifications"))
        self._hotkey_title.setText(self._catalog.t("settings.hotkey"))
        self._hotkey_clear.setText(self._catalog.t("settings.hotkey_clear"))
        self._refresh_hotkey_hint()

    def reload_values(self) -> None:
        """Copy the view model's values into the widgets."""
        self._notifications.setChecked(self._vm.notifications)
        select_data(self._language, self._vm.ui_language)
        select_data(self._theme, self._vm.theme)
        self._hotkey.setKeySequence(text_to_sequence(self._vm.hotkey))
        self._refresh_hotkey_hint()

    # --- handlers ------------------------------------------------------------------------
    def _on_language_changed(self, index: int) -> None:
        code = self._language.itemData(index)
        if isinstance(code, str):
            self._vm.set_ui_language(code)

    def _on_theme_changed(self, index: int) -> None:
        value = self._theme.itemData(index)
        if isinstance(value, str):
            self._vm.set_theme(value)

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
        self._hotkey_hint.setVisible(not self._vm.hotkey)
