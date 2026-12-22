"""Recent activity and the card names of the AI agents section (M14-T17), offscreen.

The calls come from a fake source that counts its reads; the service is ``FakeAgents``. App names
are synthetic, including one that looks like rich text: it must show literally.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from docsearch.domain.agent import AgentCall, AgentClient, AgentClientState
from docsearch.gui.viewmodels.agents_activity import ACTIVITY_PAGE_SIZE, activity_page
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.views.agents_page import AgentsPage
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_agents_vm import APP, HELPER, FakeAgents, _apps

pytestmark = pytest.mark.gui

AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
RICH_NAME = "<b>Bold Agent</b>"


class CountingCalls:
    """A call source that counts its reads and returns the calls it was given."""

    def __init__(self, calls: list[AgentCall]) -> None:
        self.calls = calls
        self.reads = 0

    def __call__(self) -> tuple[AgentCall, ...]:
        self.reads += 1
        return tuple(self.calls)


def _calls(count: int) -> list[AgentCall]:
    """``count`` calls, newest first: client ``agent-0`` is the newest."""
    return [
        AgentCall(at=AT, client=f"agent-{index}", tool="search_documents", allowed=index % 2 == 0)
        for index in range(count)
    ]


def _page(
    qtbot: QtBot, fake: FakeAgents, source: CountingCalls
) -> tuple[AgentsPage, AgentsViewModel]:
    vm = AgentsViewModel(fake, runner=sync_runner, activity=source)
    vm.refresh()
    page = AgentsPage(vm, english_catalog(), ask=lambda _w: True, confirm=lambda _n: True)
    qtbot.addWidget(page)
    return page, vm


def test_a_page_of_ten_rows_newest_first(qtbot: QtBot) -> None:
    source = CountingCalls(_calls(25))
    page, vm = _page(qtbot, FakeAgents(_apps(), enabled=True), source)
    vm.refresh_activity()
    view = page.activity_view()
    assert view.row_count() == ACTIVITY_PAGE_SIZE
    assert view.cell_text(0, 1) == "agent-0"
    assert view.cell_text(9, 1) == "agent-9"
    assert view.header_text(0) == "Time"


def test_next_and_previous_page_show_the_other_calls(qtbot: QtBot) -> None:
    source = CountingCalls(_calls(25))
    page, vm = _page(qtbot, FakeAgents(_apps(), enabled=True), source)
    vm.refresh_activity()
    vm.turn_activity_page(1)
    assert vm.activity_page.page == 1
    assert page.activity_view().cell_text(0, 1) == "agent-10"
    vm.turn_activity_page(5)
    assert vm.activity_page.page == 2
    assert page.activity_view().row_count() == 5
    vm.turn_activity_page(-9)
    assert vm.activity_page.page == 0


def test_rows_show_time_app_tool_and_allowed_or_blocked(qtbot: QtBot) -> None:
    calls = [
        AgentCall(at=AT, client=APP, tool="read_page", allowed=False),
        AgentCall(at=AT, client=HELPER, tool="search_documents", allowed=True),
    ]
    page, vm = _page(qtbot, FakeAgents(_apps(), enabled=True), CountingCalls(calls))
    vm.refresh_activity()
    view = page.activity_view()
    assert view.cell_text(0, 1) == APP
    assert view.cell_text(0, 2) == "Read a page"
    assert view.cell_text(0, 3) == "blocked"
    assert view.cell_text(1, 2) == "Search documents"
    assert view.cell_text(1, 3) == "allowed"


def test_an_app_name_that_looks_like_rich_text_shows_literally(qtbot: QtBot) -> None:
    fake = FakeAgents([], enabled=True)
    fake.clients_list.append(_rich_client())
    calls = [AgentCall(at=AT, client=RICH_NAME, tool="search_documents", allowed=True)]
    page, vm = _page(qtbot, fake, CountingCalls(calls))
    page.resize(720, 600)
    page.show()
    vm.refresh_activity()
    card = page.card_widgets()[0]
    assert card.name_label.textFormat() == Qt.TextFormat.PlainText
    assert card.name_label.text() == RICH_NAME
    assert page.activity_view().cell_text(0, 1) == RICH_NAME


def _rich_client() -> AgentClient:
    return AgentClient(
        name=RICH_NAME,
        version_seen="0.1",
        state=AgentClientState.APPROVED,
        text_allowed=False,
        first_seen=AT,
        approved_at=AT,
        last_used=None,
    )


def test_a_long_name_is_cut_to_the_card_width(qtbot: QtBot) -> None:
    long_name = "Agent " + "x" * 200
    fake = FakeAgents([], enabled=True)
    fake.clients_list.append(_named_client(long_name))
    page, _vm = _page(qtbot, fake, CountingCalls([]))
    page.resize(720, 600)
    page.show()
    label = page.card_widgets()[0].name_label
    assert label.text().endswith("\u2026")
    assert len(label.text()) < len(long_name)
    assert page.card_widgets()[0].name == long_name


def _named_client(name: str) -> AgentClient:
    return AgentClient(
        name=name,
        version_seen="0.1",
        state=AgentClientState.PENDING,
        text_allowed=False,
        first_seen=AT,
        approved_at=None,
        last_used=None,
    )


def test_hidden_page_never_reads_the_recent_calls(qtbot: QtBot) -> None:
    source = CountingCalls(_calls(3))
    fake = FakeAgents(_apps(), enabled=True)
    page, vm = _page(qtbot, fake, source)
    for _ in range(25):
        vm.tick(visible=False)
    assert source.reads == 0
    page.show()
    assert source.reads == 1
    page.hide()
    reads_hidden = source.reads
    vm.tick(visible=False)
    assert source.reads == reads_hidden


def test_redraw_with_the_same_data_triggers_no_action(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    page, vm = _page(qtbot, fake, CountingCalls(_calls(2)))
    switches = [card.details_switch.isChecked() for card in page.card_widgets()]
    for _ in range(3):
        vm.refresh()
        vm.refresh_activity()
    assert fake.calls == []
    assert [card.details_switch.isChecked() for card in page.card_widgets()] == switches


def test_a_cards_switch_follows_the_model_after_a_redraw(qtbot: QtBot) -> None:
    fake = FakeAgents(_apps(), enabled=True)
    page, vm = _page(qtbot, fake, CountingCalls([]))
    other = next(card for card in page.card_widgets() if card.name == "Other Agent")
    other.text_switch.setChecked(True)  # a stale click that was never sent
    vm.refresh()
    assert other.text_switch.isChecked() is False
    assert fake.calls == []


def test_the_calls_table_is_empty_before_any_call(qtbot: QtBot) -> None:
    page, vm = _page(qtbot, FakeAgents(_apps(), enabled=True), CountingCalls([]))
    vm.refresh_activity()
    assert page.activity_view().row_count() == 0


def test_activity_page_clamps_and_counts_pages() -> None:
    calls = tuple(_calls(21))
    first = activity_page(calls, 0)
    assert (first.page, first.page_count, len(first.rows)) == (0, 3, 10)
    last = activity_page(calls, 99)
    assert (last.page, last.page_count, len(last.rows)) == (2, 3, 1)
    empty = activity_page((), 4)
    assert (empty.page, empty.page_count, empty.rows) == (0, 1, ())
