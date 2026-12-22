"""The AI agents tab of Settings and its page (M12-T06, M14-T17), offscreen, on a fake service.

The view model is real (``AgentsViewModel`` with a synchronous runner) over ``FakeAgents``; the
warning answers come from ``FakeAsk`` and the revoke answers from ``FakeConfirm``, so no dialog is
ever run. Agent app names are synthetic.
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QPushButton, QTabWidget, QWidget
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION, AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel, AgentWarning, ConnectSnippets
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.agent_card import AgentCardWidget
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agents_page import AgentsPage
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.widgets.agent_banner import AgentBanner
from docsearch.services.agent_access import AgentClientNotFoundError
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_agents_vm import APP, HELPER, FakeAgents, _apps, _client
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui

OTHER = "Other Agent"
OLD = "Old Agent"
FAILED_TEXT = "DocSearch could not save the change. See the log."
NOT_FOUND_TEXT = "This AI app is no longer in the list."
NONE_YET = "No AI app has connected yet."
WARNING_CHANGED = "The warning changed. Turn access on again to accept it."


class FakeAsk:
    """Records the warnings asked and gives the answers in order (True when none is left)."""

    def __init__(self, *answers: bool) -> None:
        self.answers = list(answers)
        self.asked: list[AgentWarning] = []

    def __call__(self, warning: AgentWarning) -> bool:
        self.asked.append(warning)
        return self.answers.pop(0) if self.answers else True


class FakeConfirm:
    """Records the apps a revoke was asked for and gives one answer for all of them."""

    def __init__(self, answer: bool = True) -> None:
        self.answer = answer
        self.asked: list[str] = []

    def __call__(self, name: str) -> bool:
        self.asked.append(name)
        return self.answer


def _page(
    qtbot: QtBot,
    fake: FakeAgents,
    ask: FakeAsk | None = None,
    catalog: Catalog | None = None,
    confirm: FakeConfirm | None = None,
) -> tuple[AgentsPage, AgentsViewModel]:
    vm = AgentsViewModel(fake, runner=sync_runner)
    vm.refresh()
    page = AgentsPage(
        vm,
        english_catalog() if catalog is None else catalog,
        ask=ask,
        confirm=confirm,
    )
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


def _card(page: AgentsPage, name: str) -> AgentCardWidget:
    matches = [card for card in page.card_widgets() if card.name == name]
    assert len(matches) == 1, name
    return matches[0]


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


def test_details_switch_on_shows_one_warning(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    _card(page, APP).details_switch.click()
    assert ask.asked == [AgentWarning.CLOUD]
    assert fake.calls == [("approve", APP, False, WARNING_VERSION)]


def test_text_switch_on_shows_two_warnings(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    _card(page, OTHER).text_switch.click()
    assert ask.asked == [AgentWarning.CLOUD, AgentWarning.TEXT]
    assert fake.calls == [("approve", OTHER, True, WARNING_VERSION)]


def test_declining_the_text_warning_changes_nothing_and_puts_the_switch_back(
    qtbot: QtBot,
) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk(True, False)
    page, vm = _page(qtbot, fake, ask)
    _card(page, OTHER).text_switch.click()
    assert ask.asked == [AgentWarning.CLOUD, AgentWarning.TEXT]
    assert fake.calls == []
    assert vm.consent is None
    assert _card(page, OTHER).text_switch.isChecked() is False


def test_text_switch_off_keeps_the_file_details_without_a_warning(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    page, _vm = _page(qtbot, fake, ask)
    _card(page, HELPER).text_switch.click()
    assert ask.asked == []
    assert fake.calls == [("remove_text", HELPER)]


def test_details_switch_off_revokes_after_confirmation_and_turn_off_asks_nothing(
    qtbot: QtBot,
) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    ask = FakeAsk()
    confirm = FakeConfirm(True)
    page, _vm = _page(qtbot, fake, ask, confirm=confirm)
    _card(page, HELPER).details_switch.click()
    _button(page, "Turn off").click()
    assert ask.asked == []
    assert confirm.asked == [HELPER]
    assert fake.calls == [("revoke", HELPER), ("disable",)]


def test_cancelled_revoke_changes_nothing_and_puts_the_switch_back(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    confirm = FakeConfirm(False)
    page, _vm = _page(qtbot, fake, confirm=confirm)
    _card(page, HELPER).details_switch.click()
    _card(page, HELPER).revoke_button.click()
    assert confirm.asked == [HELPER, HELPER]
    assert fake.calls == []
    assert _card(page, HELPER).details_switch.isChecked() is True


def test_revoke_button_asks_then_revokes_only_for_approved_apps(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    confirm = FakeConfirm(True)
    page, _vm = _page(qtbot, fake, confirm=confirm)
    assert _card(page, OLD).revoke_button.isHidden() is True
    _card(page, HELPER).revoke_button.click()
    assert confirm.asked == [HELPER]
    assert fake.calls == [("revoke", HELPER)]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (HELPER, (True, True, True, True)),  # approved with text
        (OTHER, (True, False, True, True)),  # approved with file details only
        (APP, (False, False, False, True)),  # pending: no switch on, can be declined
        (OLD, (False, False, False, False)),  # revoked: switches off, text disabled
    ],
)
def test_switches_follow_the_app_state(
    qtbot: QtBot, name: str, expected: tuple[bool, bool, bool, bool]
) -> None:
    page, _vm = _page(qtbot, FakeAgents(_apps(), enabled=True))
    card = _card(page, name)
    details, text, text_enabled, revoke_offered = expected
    assert card.details_switch.isChecked() is details
    assert card.text_switch.isChecked() is text
    assert card.text_switch.isEnabled() is text_enabled
    assert card.revoke_button.isHidden() is (not revoke_offered)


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
    page, _vm = _page(qtbot, fake, confirm=FakeConfirm(True))
    _card(page, HELPER).revoke_button.click()
    assert _label(page, message).isHidden() is False


def test_empty_list_shows_the_none_yet_label(qtbot: QtBot) -> None:
    empty_page, _vm = _page(qtbot, FakeAgents([]))
    assert _label(empty_page, NONE_YET).isHidden() is False
    full_page, _vm2 = _page(qtbot, FakeAgents(_apps()))
    assert _label(full_page, NONE_YET).isHidden() is True


def test_each_card_shows_its_name_and_status(qtbot: QtBot) -> None:
    page, _vm = _page(qtbot, FakeAgents(_apps(), enabled=True))
    page.resize(720, 600)
    page.show()
    pill = _card(page, APP).status_pill
    assert pill.text() == "Waiting for approval"
    assert _card(page, HELPER).status_pill.text() == "Approved"
    assert _card(page, OLD).status_pill.text() == "Revoked"
    assert _card(page, APP).name_label.text() == APP


def test_cards_are_kept_when_the_data_is_unchanged(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    page, vm = _page(qtbot, fake)
    before = {card.name: card for card in page.card_widgets()}
    fake.clients_list.insert(0, _client("New Agent", AgentClientState.PENDING))
    vm.refresh()
    after = {card.name: card for card in page.card_widgets()}
    assert "New Agent" in after
    assert after[APP] is before[APP]
    assert after[HELPER] is before[HELPER]
    assert page.card_widgets()[0].name == "New Agent"
    vm.refresh()
    again = {card.name: card for card in page.card_widgets()}
    assert all(again[name] is after[name] for name in after)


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
    assert _card(page, HELPER).details_switch.text() == "Tìm và xem thông tin tệp"
    assert page.activity_view().header_text(0) == "Thời gian"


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
    assert tabs.tabText(tabs.currentIndex()) == "Connected AI apps"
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


def test_banner_says_offline_when_off_and_amber_when_on(qtbot: QtBot) -> None:
    off_page, _vm = _page(qtbot, FakeAgents([], enabled=False))
    off_banner = off_page.findChild(AgentBanner)
    assert off_banner is not None
    assert off_banner.title.text() == "100 % offline"
    assert off_banner.on is False
    assert _button(off_page, "Turn on…").isEnabled() is True
    on_page, _vm2 = _page(qtbot, FakeAgents(_apps(), enabled=True))
    on_banner = on_page.findChild(AgentBanner)
    assert on_banner is not None
    assert on_banner.on is True
    assert on_banner.title.text() == "Only approved AI apps can search your documents."
    assert _button(on_page, "Turn off").isEnabled() is True


def test_a_pending_app_can_be_declined_without_a_question(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    confirm = FakeConfirm(False)
    page, _vm = _page(qtbot, fake, confirm=confirm)
    button = _card(page, APP).revoke_button

    assert button.text() == "Decline"
    button.click()

    assert fake.calls == [("revoke", APP)]
