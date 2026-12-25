"""The top bar and its four named tabs (M14-T05): order, clicks, Ctrl+1..4, height, pill, themes.

The window is built over the fakes of the other window tests; nothing opens an index or a file.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import ThemeController
from docsearch.gui.theme.fonts import load_fonts
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import (
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_SEARCH,
    TAB_SETTINGS,
    MainWindow,
)
from docsearch.gui.views.top_bar import TOP_BAR_HEIGHT_PX
from docsearch.gui.widgets.pill import StatusPill, Tone
from docsearch.gui.widgets.tooltips import icon_buttons_without_tooltip
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_app_shell import _settings_factory, _window
from tests.gui.test_invoices_page import FakeAnswers, FakeInvoiceSource, FakeOpener, _rows
from tests.gui.test_main_window_summary import FakeProblems, FakeRuns
from tests.gui.test_overview_page import FakeShell, _report

# The theme_app fixture puts the app style, palette, font and sheet back after the test.
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture used by the theme test

pytestmark = pytest.mark.gui

TAB_ORDER = (TAB_SEARCH, TAB_INVOICES, TAB_OVERVIEW, TAB_SETTINGS)
SHORTCUTS = (
    (Qt.Key.Key_1, TAB_SEARCH),
    (Qt.Key.Key_2, TAB_INVOICES),
    (Qt.Key.Key_3, TAB_OVERVIEW),
    (Qt.Key.Key_4, TAB_SETTINGS),
)


def _full_window(qtbot: QtBot, catalog: Catalog) -> MainWindow:
    """Every tab of the app: search, invoices, overview and settings (the Activity tab is gone)."""
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=lambda args: None, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    invoices = InvoicesViewModel(
        FakeInvoiceSource(_rows()), FakeAnswers(), FakeOpener(), catalog, runner=sync_runner
    )
    window = MainWindow(
        search,
        shell,
        catalog,
        activity=ActivityViewModel(status=FakeRuns(), runner=sync_runner),
        problems=ProblemsViewModel(service=FakeProblems(), runner=sync_runner),
        invoices=invoices,
        overview=OverviewViewModel(FakeShell(_report())),
        settings_factory=_settings_factory(catalog),
    )
    qtbot.addWidget(window)
    window.show()
    return window


def test_the_tabs_are_in_the_named_order(qtbot: QtBot) -> None:
    window = _full_window(qtbot, english_catalog())
    assert window.top_bar.tab_ids() == TAB_ORDER


@pytest.mark.parametrize("tab_id", TAB_ORDER)
def test_each_tab_button_shows_its_page(qtbot: QtBot, tab_id: str) -> None:
    window = _full_window(qtbot, english_catalog())
    window.top_bar.tab_button(tab_id).click()
    assert window.current_tab() == tab_id
    assert window.top_bar.tab_button(tab_id).property("current") is True


@pytest.mark.parametrize(("key", "tab_id"), SHORTCUTS)
def test_ctrl_digit_opens_the_tab(qtbot: QtBot, key: Qt.Key, tab_id: str) -> None:
    window = _full_window(qtbot, english_catalog())
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    # Start on another tab than the one the shortcut opens, so the key does something.
    window.show_tab(TAB_SEARCH if tab_id != TAB_SEARCH else TAB_SETTINGS)
    qtbot.keyClick(window, key, Qt.KeyboardModifier.ControlModifier)
    assert window.current_tab() == tab_id


def test_ctrl_4_does_nothing_when_the_window_has_no_settings_page(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)
    assert TAB_SETTINGS not in window.top_bar.tab_ids()
    qtbot.keyClick(window, Qt.Key.Key_4, Qt.KeyboardModifier.ControlModifier)
    assert window.current_tab() == TAB_SEARCH


def test_the_top_bar_is_48_pixels_high(qtbot: QtBot) -> None:
    window = _full_window(qtbot, english_catalog())
    assert TOP_BAR_HEIGHT_PX == 48
    assert window.top_bar.height() == 48
    assert window.top_bar.minimumHeight() == window.top_bar.maximumHeight() == 48


def test_the_bar_has_no_gear_and_no_language_menu_button(qtbot: QtBot) -> None:
    window = _full_window(qtbot, english_catalog())
    assert not hasattr(window.top_bar, "settings_button")
    assert not hasattr(window.top_bar, "language_button")
    assert [b for b in window.top_bar.findChildren(QToolButton) if b.menu() is not None] == []


def test_the_offline_pill_is_in_the_bar_with_its_tooltip(qtbot: QtBot) -> None:
    catalog = english_catalog()
    window = _full_window(qtbot, catalog)
    pill = window.top_bar.findChild(StatusPill)
    assert pill is not None
    assert pill.text() == "Offline"
    assert pill.tone is Tone.SUCCESS
    assert pill.toolTip() == "Works without internet \u2013 nothing leaves this PC"
    assert pill.toolTip() == catalog.t("topbar.offline_tip")


def test_the_help_button_has_the_user_guide_tooltip(qtbot: QtBot) -> None:
    catalog = english_catalog()
    window = _full_window(qtbot, catalog)
    assert window.top_bar.help_button.text() == "?"
    assert window.top_bar.help_button.toolTip() == catalog.t("topbar.help_tip")


def test_every_icon_button_of_the_bar_has_a_tooltip(qtbot: QtBot) -> None:
    window = _full_window(qtbot, english_catalog())
    assert icon_buttons_without_tooltip(window.top_bar) == []


def test_the_agents_badge_keeps_a_tooltip_when_hidden(qtbot: QtBot) -> None:
    window = _full_window(qtbot, english_catalog())
    assert window.top_bar.agents_badge.isHidden() is True
    assert icon_buttons_without_tooltip(window.top_bar) == []


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.usefixtures("theme_app")
def test_the_bar_is_the_same_in_both_themes(qtbot: QtBot, mode: str) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    controller = ThemeController(app, load_fonts(QFontDatabase()), mode, lambda: "light")
    window = _full_window(qtbot, english_catalog())
    app.processEvents()
    assert window.top_bar.height() == TOP_BAR_HEIGHT_PX
    assert icon_buttons_without_tooltip(window.top_bar) == []
    window.top_bar.tab_button(TAB_SETTINGS).click()
    assert window.current_tab() == TAB_SETTINGS
    controller.deleteLater()
