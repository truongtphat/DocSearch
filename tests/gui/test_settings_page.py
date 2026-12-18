"""The Settings tab of the main window (M14-T05): rebuild on show, Save, Revert, entry points."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit, QTabWidget
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import ERROR_NIGHTLY_TIME, SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import TAB_SETTINGS, MainWindow
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.views.settings_general import NIGHTLY_TIME_LENGTH
from docsearch.gui.views.settings_page import SettingsPage
from docsearch.gui.views.settings_panel import SettingsPanel
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, english_catalog, sync_runner
from tests.gui.test_agents_badge import TWO_PENDING
from tests.gui.test_agents_vm import FakeAgents
from tests.gui.test_app_shell import _settings_factory
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui


class Counter:
    """How many view models the page has asked for."""

    def __init__(self) -> None:
        self.count = 0


def _page(qtbot: QtBot, catalog: Catalog) -> tuple[SettingsPage, FakeSave, Counter]:
    log = Log()
    save = FakeSave(log)
    counter = Counter()

    def factory() -> SettingsViewModel:
        counter.count += 1
        return SettingsViewModel(
            base=Settings(),
            save=save,
            indexer=FakeIndexer(log),
            maintenance=FakeMaintenance(log),
            catalog=catalog,
        )

    page = SettingsPage(factory, catalog)
    qtbot.addWidget(page)
    page.show()
    return page, save, counter


def _button(page: SettingsPage, text: str) -> ActionButton:
    for button in page.findChildren(ActionButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button with the text {text!r}")


def _notifications(page: SettingsPage, catalog: Catalog) -> QCheckBox:
    for box in page.findChildren(QCheckBox):
        if box.text() == catalog.t("settings.notifications"):
            return box
    raise AssertionError("no notifications checkbox")


def _settings_page(window: MainWindow) -> SettingsPage:
    page = window.findChild(SettingsPage)
    assert page is not None
    return page


def _section(page: SettingsPage) -> str:
    panel = page.findChild(SettingsPanel)
    assert panel is not None
    return panel.current_section()


def _agents_window(qtbot: QtBot, catalog: Catalog) -> MainWindow:
    """A main window with the AI agents tab, over fakes with two apps waiting for approval."""
    agents = AgentsViewModel(FakeAgents(list(TWO_PENDING), enabled=True), runner=sync_runner)
    agents.refresh()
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
    window = MainWindow(
        search,
        shell,
        catalog,
        agents=agents,
        settings_factory=_settings_factory(catalog),
    )
    qtbot.addWidget(window)
    window.show()
    return window


def test_the_panel_is_built_again_on_every_show(qtbot: QtBot) -> None:
    page, _save, counter = _page(qtbot, english_catalog())
    assert counter.count == 1
    page.hide()
    page.show()
    assert counter.count == 2


def test_save_forwards_the_change_to_the_view_model(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, save, _counter = _page(qtbot, catalog)
    box = _notifications(page, catalog)
    box.setChecked(not box.isChecked())

    _button(page, catalog.t("settings.save")).click()

    assert save.saved[-1].notifications is box.isChecked()


def test_save_shows_the_refusal_of_a_bad_nightly_time(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, save, _counter = _page(qtbot, catalog)
    # Spin boxes hold line edits of their own; the nightly time is the one of 5 characters.
    time_edit = next(
        e for e in page.findChildren(QLineEdit) if e.maxLength() == NIGHTLY_TIME_LENGTH
    )
    time_edit.setText("25:99")

    _button(page, catalog.t("settings.save")).click()

    shown = [label.text() for label in page.findChildren(QLabel)]
    assert catalog.t(ERROR_NIGHTLY_TIME) in shown
    assert save.saved == []


def test_revert_discards_an_edit(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, save, _counter = _page(qtbot, catalog)
    original = _notifications(page, catalog).isChecked()
    _notifications(page, catalog).setChecked(not original)

    _button(page, catalog.t("settings.revert")).click()

    assert _notifications(page, catalog).isChecked() is original
    assert save.saved == []


def test_the_title_and_the_buttons_follow_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _save, _counter = _page(qtbot, catalog)
    catalog.set_language("vi")
    labels = [label.text() for label in page.findChildren(QLabel)]
    assert catalog.t("settings.page_title") in labels
    assert _button(page, catalog.t("settings.save")).text() == "Lưu"
    assert _button(page, catalog.t("settings.revert")).text() == "Hoàn tác"


def test_open_settings_with_agents_selects_the_agents_section(qtbot: QtBot) -> None:
    window = _agents_window(qtbot, english_catalog())

    window.open_settings("agents")

    assert window.current_tab() == TAB_SETTINGS
    assert _section(_settings_page(window)) == "agents"


def test_the_agent_badge_opens_the_settings_tab_on_the_agents_section(qtbot: QtBot) -> None:
    window = _agents_window(qtbot, english_catalog())
    # The same wiring as the desktop app (app.py): the badge opens the agents section.
    window.top_bar.badge_clicked.connect(lambda: window.open_settings("agents"))

    window.top_bar.agents_badge.click()

    assert window.current_tab() == TAB_SETTINGS
    assert _section(_settings_page(window)) == "agents"


def test_open_settings_without_a_section_opens_the_general_section(qtbot: QtBot) -> None:
    window = _agents_window(qtbot, english_catalog())
    window.show_tab("search")

    window.open_settings()

    assert window.current_tab() == TAB_SETTINGS
    assert _section(_settings_page(window)) == "general"


def test_the_settings_dialog_still_builds_over_the_same_panel(qtbot: QtBot) -> None:
    catalog = english_catalog()
    log = Log()
    vm = SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )
    dialog = SettingsDialog(vm, catalog)
    qtbot.addWidget(dialog)
    tabs = dialog.findChild(QTabWidget)
    assert dialog.windowTitle() == catalog.t("settings.title")
    assert tabs is not None
    assert tabs.count() == 2
