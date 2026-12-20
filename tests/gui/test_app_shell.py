"""The app shell of the main window (M8-T04): top bar, tabs, pages, settings, language, tray.

The view models are the fakes of the other window tests. Nothing here opens an index or a file;
the result actions use the fake rig of the actions tests.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtWidgets import (
    QPushButton,
    QSystemTrayIcon,
    QToolBar,
    QToolButton,
    QWidget,
)
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.tray import DesktopTray
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.activity_page import ActivityPage
from docsearch.gui.views.main_window import TAB_ACTIVITY, TAB_SEARCH, TAB_SETTINGS, MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_actions import FakeCopies, Rig
from tests.gui.test_main_window_summary import FakeProblems, FakeRuns
from tests.gui.test_saved_searches_vm import FakeSavedService
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui

EXPORT_TEXT = "Export to Excel..."


def _no_launch(args: object) -> None:
    raise AssertionError(f"the shell must not start the indexer: {args!r}")


def _window(
    qtbot: QtBot,
    *,
    catalog: Catalog | None = None,
    actions: ActionsViewModel | None = None,
    on_problems_opened: Callable[[], None] | None = None,
    settings_factory: Callable[[], SettingsViewModel] | None = None,
) -> tuple[MainWindow, ShellViewModel]:
    text = english_catalog() if catalog is None else catalog
    saved_service = FakeSavedService()
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
        recent=saved_service,
    )
    saved = SavedSearchesViewModel(
        service=saved_service,
        search=search,
        index_exists=lambda: True,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(
        search,
        shell,
        text,
        actions=actions,
        saved=saved,
        activity=ActivityViewModel(status=FakeRuns(), runner=sync_runner),
        problems=ProblemsViewModel(service=FakeProblems(), runner=sync_runner),
        on_problems_opened=on_problems_opened,
        settings_factory=settings_factory,
    )
    qtbot.addWidget(window)
    window.show()
    return window, shell


def _settings_factory(catalog: Catalog) -> Callable[[], SettingsViewModel]:
    """A settings view model over fakes, built again on every call, as the app does."""
    log = Log()
    return lambda: SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )


@pytest.fixture
def no_system_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))


def _button_with_text(window: MainWindow, text: str) -> QPushButton:
    for button in window.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no push button reads {text!r}")


def test_search_is_the_default_tab_and_show_search_focuses_the_box(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)

    assert window.current_tab() == TAB_SEARCH
    window.show_tab(TAB_ACTIVITY)
    window.show_search()

    assert window.current_tab() == TAB_SEARCH
    assert window.search_page.isVisible()
    window.activateWindow()
    qtbot.waitUntil(window.search_page._edit.hasFocus)


def test_each_tab_button_switches_the_stacked_page(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)
    activity_page = window.findChild(ActivityPage)
    assert activity_page is not None

    window.top_bar.tab_button(TAB_ACTIVITY).click()

    assert window.current_tab() == TAB_ACTIVITY
    assert activity_page.isVisible()
    assert not window.search_page.isVisible()

    window.top_bar.tab_button(TAB_SEARCH).click()

    assert window.current_tab() == TAB_SEARCH
    assert window.search_page.isVisible()
    assert not activity_page.isVisible()


def test_open_activity_shows_the_activity_tab_and_calls_the_hook_once(qtbot: QtBot) -> None:
    opened: list[int] = []
    window, _shell = _window(qtbot, on_problems_opened=lambda: opened.append(1))

    window.open_activity()

    assert window.current_tab() == TAB_ACTIVITY
    assert opened == [1]


def test_the_status_bar_details_button_opens_the_activity_tab(qtbot: QtBot) -> None:
    opened: list[int] = []
    window, _shell = _window(qtbot, on_problems_opened=lambda: opened.append(1))

    # M14-T06 locator edit: Details left the footer row and is the entry of the ⋯ menu.
    details = window._activity_bar.menu.details_action
    assert details is not None
    details.trigger()

    assert window.current_tab() == TAB_ACTIVITY
    assert opened == [1]


def test_the_settings_button_calls_the_handler(qtbot: QtBot) -> None:
    # M14-T05 locator edit: the gear is gone; the open-settings entry is now the Settings tab.
    catalog = english_catalog()
    window, _shell = _window(qtbot, catalog=catalog, settings_factory=_settings_factory(catalog))

    window.open_settings()

    assert window.current_tab() == TAB_SETTINGS
    assert window.top_bar.tab_button(TAB_SETTINGS).text() == catalog.t("tab.settings")


def test_the_language_menu_switches_the_catalog_and_the_tab_texts(qtbot: QtBot) -> None:
    # M14-T05 locator edit: the language menu is the VI | EN toggle of the top bar.
    catalog = english_catalog()
    window, _shell = _window(qtbot, catalog=catalog)
    assert window.top_bar.tab_button(TAB_ACTIVITY).text() == "Activity"

    window.top_bar.language_toggle.button("vi").click()

    assert catalog.language == "vi"
    assert window.top_bar.tab_button(TAB_ACTIVITY).text() == catalog.t("tab.activity")
    assert window.top_bar.tab_button(TAB_ACTIVITY).text() != "Activity"


def test_the_window_has_no_menu_bar_actions_and_no_toolbar(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)

    assert window.menuBar().actions() == []
    assert window.findChildren(QToolBar) == []


def test_the_top_bar_lists_search_then_activity(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)

    assert window.top_bar.tab_ids() == (TAB_SEARCH, TAB_ACTIVITY)


def test_a_page_added_first_becomes_the_first_tab(qtbot: QtBot) -> None:
    window, _shell = _window(qtbot)
    page = QWidget()
    qtbot.addWidget(page)
    window.add_page("overview", "tab.overview", page, first=True)

    assert window.top_bar.tab_ids() == ("overview", TAB_SEARCH, TAB_ACTIVITY)
    window.show_tab("overview")
    assert page.isVisible()
    with pytest.raises(ValueError):
        window.add_page("overview", "tab.overview", QWidget(), first=True)


def test_export_and_save_are_buttons_on_the_search_page(qtbot: QtBot, tmp_path: Path) -> None:
    catalog = english_catalog()
    rig = Rig(tmp_path, copies=FakeCopies({}), active=None)
    window, _shell = _window(qtbot, catalog=catalog, actions=rig.model)

    buttons = window.search_page.findChildren(QToolButton)
    texts = {
        action.text()
        for button in buttons
        if (menu := button.menu()) is not None
        for action in menu.actions()
    }

    assert EXPORT_TEXT in texts
    assert catalog.t("saved.save") in texts


def test_the_tray_show_window_brings_the_search_tab_forward(
    qtbot: QtBot, no_system_tray: None
) -> None:
    catalog = english_catalog()
    window, shell = _window(qtbot, catalog=catalog)
    tray = DesktopTray(window, shell, catalog)
    window.show_tab(TAB_ACTIVITY)

    tray.show_window()

    assert window.current_tab() == TAB_SEARCH
    assert window.isVisible()
