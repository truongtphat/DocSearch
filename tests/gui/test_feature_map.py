"""Feature map (M14-T19): every action of the feature map is still in the window, exactly once.

The window is built the way the app builds it (``_make_window``) and every tab is opened in turn.
The log window, the Extract archives dialog, the first-run wizard and the tray menu are built on
their own. Each action is found by its object name (``baseline_locators.ACTIONS``); the second test
checks that every row of the feature map in the plan is covered or listed as dropped. A failure
names the action. The seeded data is synthetic: one watched folder and one AI app.

Each screen is built once per module: its object names are counted into plain data, the Qt objects
are closed and deleted at once, and the cases of that screen read the count. Every case still builds
its screen when it runs alone.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QObject, QThreadPool
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.gui import object_names as names
from docsearch.gui.app import _make_window
from docsearch.gui.config_io import config_loader, config_saver
from docsearch.gui.container import GuiContainer, build_archives_view_model, build_gui_container
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.standard_folders import standard_folders
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.views.archives_dialog import ArchivesDialog
from docsearch.gui.views.log_window import LogWindow
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.window_tabs import (
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_SEARCH,
    TAB_SETTINGS,
)
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.daemon import DaemonState
from tests.gui.baseline_locators import ACTIONS, ActionLocator

pytestmark = pytest.mark.gui

# Rows of the feature map that have no widget any more, by owner decision. M14-T25 dropped the
# "Group by file" switch: results are always grouped by file. Any other row must be covered.
DROPPED_ROWS: frozenset[str] = frozenset({'"Group by file" switch'})
TABS = (TAB_SEARCH, TAB_INVOICES, TAB_OVERVIEW, TAB_SETTINGS)
AGENT_NAME = "Synthetic Agent"
PLAN = Path(__file__).resolve().parents[2] / "docs" / "plan" / "M14-office-ui.md"
FEATURE_MAP_HEADING = "### Feature map"  # the title continues after this prefix

# The object names of each screen, counted once per module: plain data, no Qt object.
_COUNTS: dict[str, Counter[str]] = {}


class _Handle:
    """A child process that never exits on its own."""

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Nothing to end in a test."""


def _gui(tmp_path: Path) -> GuiContainer:
    """The GUI container over a config file with one watched folder and one AI app waiting."""
    config_file = tmp_path / "config.toml"
    watched = tmp_path / "Documents"
    watched.mkdir()
    write_settings(Settings(ui_language="en", roots=(watched,)), config_file)
    indexer = IndexerProcess(
        launcher=lambda args: _Handle(), state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    AgentAccessService(load=config_loader(config_file), save=config_saver(config_file)).seen(
        AGENT_NAME, "1.0"
    )
    return build_gui_container(load_settings(config_file), config_file=config_file, indexer=indexer)


def _main_window(qtbot: QtBot, gui: GuiContainer) -> MainWindow:
    """The main window with every tab opened once, so each tab's widgets exist."""
    window = _make_window(gui, lambda: None)
    window.show()
    for tab in TABS:
        window.show_tab(tab)
        QApplication.processEvents()
    # The AI apps are read on a worker thread: wait until the seeded app's card is drawn.
    qtbot.waitUntil(lambda: bool(window.findChildren(QObject, names.AGENT_CARD)), timeout=10_000)
    return window


def _tray_menu(
    qtbot: QtBot, gui: GuiContainer, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> QObject:
    """The tray menu. The tray is built only when the system has one, so the test says it has."""
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    tray = DesktopTray(window, gui.shell, gui.catalog, hotkey_text=lambda: "Ctrl+Alt+F")
    menu = tray._menu  # the menu the tray built; it is not part of the public interface
    assert menu is not None
    return menu


def _screen(screen: str, qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> QObject:
    """Build the screen an action lives on and return its root object."""
    gui = _gui(tmp_path)
    if screen == "log":
        return LogWindow(gui.log, gui.catalog, lambda: None)
    if screen == "archives":
        return ArchivesDialog(build_archives_view_model(gui), gui.catalog)
    if screen == "wizard":
        vm = WizardViewModel(
            base=gui.load(),
            save=gui.save,
            indexer=gui.indexer,
            catalog=gui.catalog,
            suggested=standard_folders(),
        )
        return FirstRunWizard(vm, gui.catalog)
    window = _main_window(qtbot, gui)
    if screen == "tray":
        return _tray_menu(qtbot, gui, window, monkeypatch)
    assert screen == "window", screen
    return window


def _object_name_counts(root: QObject) -> Counter[str]:
    """How many objects of each name ``root`` holds: the root itself and all its children."""
    return Counter(
        obj.objectName() for obj in [root, *root.findChildren(QObject)] if obj.objectName()
    )


def _dispose(root: QObject) -> None:
    """Close and delete a screen whose names were counted: no Qt object outlives its test."""
    # Work started by the screen (the archives plan) delivers its result to it: wait for that first.
    QThreadPool.globalInstance().waitForDone(5_000)
    QApplication.processEvents()
    if isinstance(root, QWidget):
        root.close()
    root.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


def _counts(
    screen: str, qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Counter[str]:
    """The object-name counts of ``screen``; the first case that needs it builds and disposes it."""
    if screen not in _COUNTS:
        root = _screen(screen, qtbot, tmp_path, monkeypatch)
        _COUNTS[screen] = _object_name_counts(root)
        _dispose(root)
    return _COUNTS[screen]


def _plan_rows() -> tuple[str, ...]:
    """The row titles of the feature map: the first cell of each row under its heading."""
    lines = PLAN.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(FEATURE_MAP_HEADING)) + 1
    rows: list[str] = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        if line.startswith("| ") and not line.startswith(("| Today", "| ---")):
            rows.append(line.split("|")[1].strip())
    return tuple(rows)


@pytest.mark.parametrize("key", sorted(ACTIONS))
def test_each_feature_map_action_is_found_exactly_once(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    entry: ActionLocator = ACTIONS[key]
    found = _counts(entry.screen, qtbot, tmp_path, monkeypatch)[entry.object_name]

    assert found == 1, (key, entry.object_name, found)


def test_every_feature_map_row_is_covered_or_listed_as_dropped() -> None:
    rows = _plan_rows()
    covered = {entry.row for entry in ACTIONS.values()}

    assert set(rows) >= DROPPED_ROWS, sorted(DROPPED_ROWS - set(rows))
    assert [row for row in rows if row not in covered and row not in DROPPED_ROWS] == []
