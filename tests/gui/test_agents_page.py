"""The AI agents tab of Settings and its page (M12-T06), offscreen, on a fake service.

The view model is real (``AgentsViewModel`` with a synchronous runner) over ``FakeAgents``; the
warning answers come from ``FakeAsk``, so no dialog is ever run. Agent app names are synthetic.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QPushButton, QTableWidget, QTabWidget, QWidget
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION, AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel, AgentWarning, ConnectSnippets
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agents_page import AgentsPage
from docsearch.gui.views.settings import SettingsDialog
from docsearch.services.agent_access import AgentClientNotFoundError
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_agents_vm import APP, HELPER, NOW, FakeAgents, _apps, _client
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui

OTHER = "Other Agent"
OLD = "Old Agent"
FAILED_TEXT = "DocSearch could not save the change. See the log."
NOT_FOUND_TEXT = "This agent app is no longer in the list."


class FakeAsk:
    """Records the warnings asked and gives the answers in order (True when none is left)."""

    def __init__(self, *answers: bool) -> None:
        self.answers = list(answers)
        self.asked: list[AgentWarning] = []

    def __call__(self, warning: AgentWarning) -> bool:
        self.asked.append(warning)
        return self.answers.pop(0) if self.answers else True


def _page(
    qtbot: QtBot,
    fake: FakeAgents,
    ask: FakeAsk | None = None,
    catalog: Catalog | None = None,
) -> tuple[AgentsPage, AgentsViewModel]:
    vm = AgentsViewModel(fake, runner=sync_runner)
    vm.refresh()
    page = AgentsPage(vm, english_catalog() if catalog is None else catalog, ask=ask)
    qtbot.addWidget(page)
    return page, vm


def _button(page: QWidget, text: str) -> QPushButton:
    for button in page.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button with the text {text!r}")


def _label(page: QWidget, text: str) -> QLabel:
    for label in page.findChildren(QLabel):
        if label.text() == text:
            return label
    raise AssertionError(f"no label with the text {text!r}")


def _enabled(page: QWidget, texts: tuple[str, str, str]) -> tuple[bool, bool, bool]:
    first, second, third = (_button(page, text).isEnabled() for text in texts)
    return first, second, third


APPROVE, ALLOW, REVOKE = "Approve", "Allow text…", "Revoke"
NONE_YET = "No agent app has connected yet."
WARNING_CHANGED = "The warning changed. Turn access on again to accept it."


def test_turn_on_asks_once_and_enables_once(qtbot: QtBot) -> None:
    fake = FakeAgents([], enabled=False)
    ask = FakeAsk(True)
    page, _vm = _page(qtbot, fake, ask)
    _button(page, "Turn on…").click()
    assert ask.asked == [AgentWarning.CLOUD]
    assert fake.calls == [("enable", WARNING_VERSION)]
    assert _button(page, "Turn off").isEnabled() is True


def test_declined_turn_on_calls_nothing_and_leaves_no_consent(qtbot: QtBot) -> None:
    fake = FakeAgents([], enabled=False)
    ask = FakeAsk(False)
    page, vm = _page(qtbot, fake, ask)
    _button(page, "Turn on…").click()
    assert ask.asked == [AgentWarning.CLOUD]
    assert fake.calls == []
    assert vm.consent is None
    assert vm.state.enabled is False


def test_approve_shows_one_warning(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    page.select_agent(APP)
    _button(page, APPROVE).click()
    assert ask.asked == [AgentWarning.CLOUD]
    assert fake.calls == [("approve", APP, False, WARNING_VERSION)]


def test_allow_text_shows_two_warnings(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    page.select_agent(APP)
    _button(page, ALLOW).click()
    assert ask.asked == [AgentWarning.CLOUD, AgentWarning.TEXT]
    assert fake.calls == [("approve", APP, True, WARNING_VERSION)]


def test_declining_the_text_warning_changes_nothing(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk(True, False)
    page, vm = _page(qtbot, fake, ask)
    page.select_agent(APP)
    _button(page, ALLOW).click()
    assert ask.asked == [AgentWarning.CLOUD, AgentWarning.TEXT]
    assert fake.calls == []
    assert vm.consent is None


def test_revoke_and_turn_off_ask_nothing(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    page.select_agent(HELPER)
    _button(page, REVOKE).click()
    _button(page, "Turn off").click()
    assert ask.asked == []
    assert fake.calls == [("revoke", HELPER), ("disable",)]


@pytest.mark.parametrize(
    ("selected", "expected"),
    [
        (APP, (True, True, True)),  # pending: approve, allow text, revoke
        (HELPER, (False, False, True)),  # approved with text: only revoke
        (OTHER, (False, True, True)),  # approved with details: allow text, revoke
        (OLD, (True, True, False)),  # revoked: approve, allow text
        ("", (False, False, False)),  # no selection: all disabled
    ],
)
def test_buttons_follow_the_selected_row(
    qtbot: QtBot, selected: str, expected: tuple[bool, bool, bool]
) -> None:
    page, _vm = _page(qtbot, FakeAgents(_apps(), enabled=True))
    page.select_agent(selected)
    assert _enabled(page, (APPROVE, ALLOW, REVOKE)) == expected


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (AgentClientNotFoundError("no agent app with that name has connected"), NOT_FOUND_TEXT),
        (DocSearchError("could not save"), FAILED_TEXT),
    ],
)
def test_error_label_shows_the_failure(qtbot: QtBot, failure: DocSearchError, message: str) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    fake.fail_with = failure
    page, _vm = _page(qtbot, fake)
    page.select_agent(HELPER)
    _button(page, REVOKE).click()
    assert _label(page, message).isHidden() is False


def test_empty_list_shows_the_none_yet_label(qtbot: QtBot) -> None:
    empty_page, _vm = _page(qtbot, FakeAgents([]))
    assert _label(empty_page, NONE_YET).isHidden() is False
    full_page, _vm2 = _page(qtbot, FakeAgents(_apps()))
    assert _label(full_page, NONE_YET).isHidden() is True


def test_table_shows_the_five_columns(qtbot: QtBot) -> None:
    page, _vm = _page(qtbot, FakeAgents(_apps(), enabled=True))
    table = page.findChild(QTableWidget)
    assert table is not None
    assert table.columnCount() == 5
    assert [table.item(0, c).text() for c in range(5)] == [
        APP,
        "0.1",
        "Waiting for approval",
        "None",
        english_catalog().t("agents.never"),
    ]
    helper_row = [table.item(r, 0).text() for r in range(table.rowCount())].index(HELPER)
    last_used = NOW.astimezone().strftime("%Y-%m-%d %H:%M")
    assert [table.item(helper_row, c).text() for c in (2, 3, 4)] == [
        "Approved",
        "File details and text",
        last_used,
    ]


def test_selection_is_kept_across_redraws(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    page, vm = _page(qtbot, fake)
    page.select_agent(APP)
    fake.clients_list.insert(0, _client("New Agent", AgentClientState.PENDING))
    vm.refresh()
    table = page.findChild(QTableWidget)
    assert table is not None
    assert table.item(table.currentRow(), 0).text() == APP
    assert _button(page, APPROVE).isEnabled() is True


def test_warning_changed_label_shows_only_when_on_with_an_old_warning(qtbot: QtBot) -> None:
    old_fake = FakeAgents([], enabled=True)
    old_fake.warning_ok = False
    old_page, _vm = _page(qtbot, old_fake)
    assert _label(old_page, WARNING_CHANGED).isHidden() is False
    current_fake = FakeAgents([], enabled=True)
    current_page, _vm2 = _page(qtbot, current_fake)
    assert _label(current_page, WARNING_CHANGED).isHidden() is True


def test_timer_runs_only_while_the_page_is_shown(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    page, _vm = _page(qtbot, fake)
    reads_before = fake.reads
    assert page.timer_running() is False
    page.show()
    assert page.timer_running() is True
    assert fake.reads > reads_before
    page.hide()
    assert page.timer_running() is False


def test_language_switch_re_texts_the_page(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _vm = _page(qtbot, FakeAgents(_apps(), enabled=True), catalog=catalog)
    catalog.set_language("vi")
    assert _button(page, "Tắt").isEnabled() is True
    table = page.findChild(QTableWidget)
    assert table is not None
    assert table.horizontalHeaderItem(0).text() == "Tên"


def test_connect_dialog_shows_three_snippets_and_copies_one(qtbot: QtBot) -> None:
    catalog = english_catalog()
    snippets = ConnectSnippets(desktop="first", code="second", generic="third")
    dialog = AgentConnectDialog(snippets, catalog)
    qtbot.addWidget(dialog)
    assert dialog.snippet_texts() == ("first", "second", "third")
    dialog.copy_snippet(1)
    assert QGuiApplication.clipboard().text() == "second"


def test_settings_opens_on_the_agents_tab(qtbot: QtBot) -> None:
    catalog = english_catalog()
    log = Log()
    vm = SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )
    agents = AgentsViewModel(FakeAgents(_apps(), enabled=True), runner=sync_runner)
    dialog = SettingsDialog(vm, catalog, agents=agents, start_tab="agents")
    qtbot.addWidget(dialog)
    tabs = dialog.findChild(QTabWidget)
    assert tabs is not None
    assert tabs.tabText(tabs.currentIndex()) == "AI agents"
    assert dialog.findChild(AgentsPage) is not None


def test_settings_without_agents_has_no_agents_tab(qtbot: QtBot) -> None:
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
    assert dialog.findChild(AgentsPage) is None
