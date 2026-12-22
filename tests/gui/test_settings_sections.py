"""The five sections of the Settings tab (M14-T16): every setting in exactly one section.

The feature map of the settings: Chung (language, theme, shortcut, notifications), Thư mục và lịch
quét (folders, skip folders, start-up and watch, nightly, auto pause), Bản quét (OCR mode, dpi,
workers), the AI agents (T17 redesigns them) and Dành cho bộ phận IT (commands, log folder, memory,
rebuild and delete). The panel runs on fakes; texts are the English catalog.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QWidget,
)
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.views.settings_panel import SECTION_NAMES, SettingsPanel
from docsearch.gui.views.settings_sections import CONTENT_MAX_WIDTH_PX, LIST_ROWS
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui

# Every setting the window edits, and the section that holds its control.
SETTING_SECTIONS: dict[str, str] = {
    "ui_language": "general",
    "theme": "general",
    "hotkey": "general",
    "notifications": "general",
    "roots": "folders",
    "excluded_folders": "folders",
    "startup_check": "folders",
    "watch_folders": "folders",
    "nightly_enabled": "folders",
    "nightly_time": "folders",
    "auto_pause": "folders",
    "auto_pause_cpu_percent": "folders",
    "ocr_mode": "scans",
    "ocr_dpi": "scans",
    "workers": "scans",
}
# The checkboxes by their catalog key, and the section each one must be in.
CHECKBOX_SECTIONS: dict[str, str] = {
    "settings.notifications": "general",
    "settings.startup_check": "folders",
    "settings.watch_folders": "folders",
    "settings.nightly": "folders",
    "settings.auto_pause": "folders",
}
SPIN_INNER_EDIT = "qt_spinbox_lineedit"  # the line edit Qt puts inside every spin box
TAB_KEYS: tuple[str, ...] = (
    "settings.tab_general",
    "settings.tab_folders",
    "settings.tab_scans",
    "settings.tab_it",
)


def _vm(catalog: Catalog, base: Settings | None = None) -> SettingsViewModel:
    log = Log()
    return SettingsViewModel(
        base=Settings() if base is None else base,
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )


def _panel(
    qtbot: QtBot, catalog: Catalog | None = None, *, base: Settings | None = None
) -> SettingsPanel:
    used = english_catalog() if catalog is None else catalog
    panel = SettingsPanel(_vm(used, base), used)
    qtbot.addWidget(panel)
    return panel


def _sections(panel: SettingsPanel) -> dict[str, QWidget]:
    return {
        "general": panel._general,
        "folders": panel._folders,
        "scans": panel._scans,
        "it": panel._it,
    }


def _owners(panel: SettingsPanel, widget: QWidget) -> list[str]:
    """The names of the sections that contain ``widget``; one name is the rule."""
    return [name for name, section in _sections(panel).items() if section.isAncestorOf(widget)]


def test_the_section_names_are_the_five_of_the_plan() -> None:
    assert SECTION_NAMES == ("general", "folders", "scans", "agents", "it")
    assert set(SETTING_SECTIONS.values()) == {"general", "folders", "scans"}


def test_each_checkbox_is_in_exactly_one_section(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel = _panel(qtbot, catalog)
    boxes = panel.findChildren(QCheckBox)

    assert len(boxes) == len(CHECKBOX_SECTIONS)
    for key, section in CHECKBOX_SECTIONS.items():
        (box,) = [box for box in boxes if box.text() == catalog.t(key)]
        assert _owners(panel, box) == [section]


def test_each_value_control_is_in_exactly_one_section(qtbot: QtBot) -> None:
    panel = _panel(qtbot)
    expected: list[tuple[type, str, int]] = [
        (QComboBox, "general", 2),  # language, theme
        (QKeySequenceEdit, "general", 1),  # the shortcut
        (QLineEdit, "folders", 1),  # the nightly time
        (QSpinBox, "folders", 1),  # the CPU limit
        (QListWidget, "folders", 2),  # folders to search, folders to skip
        (QComboBox, "scans", 1),  # OCR mode
        (QSpinBox, "scans", 2),  # dpi, workers
    ]
    for kind, section, count in expected:
        found = [
            w
            for w in panel.findChildren(kind)
            if _owners(panel, w) == [section] and w.objectName() != SPIN_INNER_EDIT
        ]
        assert len(found) == count, (kind.__name__, section)
    assert [w for w in panel.findChildren(QSpinBox) if _owners(panel, w) == ["it"]] == []


def test_the_tabs_are_the_four_sections_and_it_is_last_without_agents(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel = _panel(qtbot, catalog)
    tabs = panel.findChild(QTabWidget)
    assert tabs is not None
    assert tabs.count() == 4
    assert [tabs.tabText(i) for i in range(tabs.count())] == [catalog.t(k) for k in TAB_KEYS]


def test_advanced_still_opens_the_it_section(qtbot: QtBot) -> None:
    panel = _panel(qtbot)
    panel.select_section("advanced")
    assert panel.current_section() == "it"
    panel.select_section("scans")
    assert panel.current_section() == "scans"


def test_an_unknown_section_name_is_refused(qtbot: QtBot) -> None:
    panel = _panel(qtbot)
    with pytest.raises(ValueError, match="no settings section"):
        panel.select_section("printing")


def test_the_dialog_opens_the_it_section_for_the_old_advanced_name(qtbot: QtBot) -> None:
    dialog = SettingsDialog(_vm(english_catalog()), english_catalog(), start_tab="advanced")
    qtbot.addWidget(dialog)
    tabs = dialog.findChild(QTabWidget)
    assert tabs is not None
    assert tabs.tabText(tabs.currentIndex()) == english_catalog().t("settings.tab_it")


def test_the_content_column_is_at_most_720_px_and_left_aligned(qtbot: QtBot) -> None:
    panel = _panel(qtbot)
    _show_wide(qtbot, panel)
    for name, section in _sections(panel).items():
        panel.select_section(name)
        qtbot.wait(20)
        assert section.maximumWidth() == CONTENT_MAX_WIDTH_PX == 720
        assert section.width() == CONTENT_MAX_WIDTH_PX
        assert section.mapTo(panel, QPoint(0, 0)).x() < 40


def test_buttons_keep_their_natural_width(qtbot: QtBot) -> None:
    panel = _panel(qtbot)
    _show_wide(qtbot, panel)
    panel.select_section("folders")
    qtbot.wait(20)
    text = english_catalog().t("settings.add")
    add = next(b for b in panel._folders.findChildren(QPushButton) if b.text() == text)
    assert add.width() < panel._folders.width() // 3


def _show_wide(qtbot: QtBot, panel: SettingsPanel) -> None:
    """Show the panel 1200 px wide and wait until Qt has laid it out."""
    panel.resize(1200, 800)
    panel.show()
    qtbot.waitExposed(panel)


def _folders_list_height(qtbot: QtBot, count: int) -> tuple[int, int, int]:
    """The height of the folders list with ``count`` folders, its row height and frame width."""
    roots = tuple(Path(f"fictional-folder-{number}") for number in range(count))
    panel = _panel(qtbot, base=Settings(roots=roots))
    _show_wide(qtbot, panel)
    folders = panel._folders._folders
    return folders.height(), folders.sizeHintForRow(0), folders.frameWidth()


def test_the_folder_list_shows_up_to_four_rows_then_scrolls(qtbot: QtBot) -> None:
    height, row, frame = _folders_list_height(qtbot, LIST_ROWS + 3)
    assert height == LIST_ROWS * row + 2 * frame


def test_the_folder_list_is_only_as_tall_as_its_rows(qtbot: QtBot) -> None:
    height, row, frame = _folders_list_height(qtbot, 1)
    assert height == row + 2 * frame


def test_the_warning_stands_with_the_values_it_is_about(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel = _panel(qtbot, catalog)
    warning = catalog.t("settings.advanced_warning")
    owners = [
        name
        for name, section in _sections(panel).items()
        if any(label.text() == warning for label in section.findChildren(QLabel))
    ]

    assert owners == ["scans"]


def test_the_shortcut_hint_takes_no_room_while_a_shortcut_is_set(qtbot: QtBot) -> None:
    general = _panel(qtbot)._general
    general._vm.set_hotkey("Ctrl+Alt+F")
    general.reload_values()
    assert general._hotkey_hint.isHidden()

    general._on_hotkey_clear()

    assert not general._hotkey_hint.isHidden()
