"""The "Lịch sử" card of the Overview (M14-T15): reading rules, the log button, the log window.

The card runs on fakes (the status service, the log source); the view models use the synchronous
runner. Names and messages are fictional.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.views.history_card import RESOURCE_REFRESH_MS, HistoryCard
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.services.metrics import ResourceFigures
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_log_vm import TODAY, FakeLogSource, entry
from tests.gui.test_status_widgets import FakeStatus, _reading, _shell

pytestmark = pytest.mark.gui

FOLDER = Path("fictional-logs")
STARTED = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def _run() -> RunSummary:
    return RunSummary(
        kind=RunKind.WATCH, started=STARTED, finished=STARTED, new=4, changed=0, deleted=0
    )


def _card(
    qtbot: QtBot,
    status: FakeStatus,
    *,
    log: LogViewModel | None = None,
    figures: ResourceFigures | None = None,
) -> HistoryCard:
    activity = ActivityViewModel(
        status, runner=sync_runner, resources=None if figures is None else lambda: figures
    )
    card = HistoryCard(
        _shell(status),
        activity,
        english_catalog(),
        log=log,
        on_save_logs=lambda: None,
    )
    qtbot.addWidget(card)
    return card


def _log(source: FakeLogSource) -> LogViewModel:
    return LogViewModel(
        source,
        english_catalog(),
        runner=sync_runner,
        today=lambda: TODAY,
        folder=FOLDER,
    )


def test_the_reads_run_on_the_tick_and_the_resource_timer_only_while_shown(qtbot: QtBot) -> None:
    status = FakeStatus(_reading(), runs=(_run(),))
    card = _card(qtbot, status, figures=ResourceFigures(3, 300 * 1024 * 1024, None, 55, None))
    assert card._timer.interval() == REFRESH_MS
    assert card._resource_timer.interval() == RESOURCE_REFRESH_MS == 2000
    assert status.run_reads == 0

    card.show()
    assert card._timer.isActive()
    assert card._resource_timer.isActive()
    reads_shown = status.run_reads
    assert reads_shown == 1

    card._timer.timeout.emit()
    assert status.run_reads == reads_shown + 1

    card.hide()
    assert not card._timer.isActive()
    assert not card._resource_timer.isActive()


def test_the_log_button_opens_one_log_window_and_reuses_it(qtbot: QtBot) -> None:
    source = FakeLogSource({TODAY: [entry(1, "Indexed folder")]})
    card = _card(qtbot, FakeStatus(_reading()), log=_log(source))
    card.show()
    assert card.log_window() is None

    card.log_button().click()
    first = card.log_window()
    assert first is not None
    assert first.isVisible()

    card.log_button().click()
    assert card.log_window() is first
    assert first.isVisible()


def test_the_log_button_is_hidden_without_a_log(qtbot: QtBot) -> None:
    card = _card(qtbot, FakeStatus(_reading()))
    card.show()

    assert card.log_button().isHidden()


def test_closing_the_card_closes_the_log_window_and_stops_its_reads(qtbot: QtBot) -> None:
    source = FakeLogSource({TODAY: [entry(1, "Indexed folder")]})
    card = _card(qtbot, FakeStatus(_reading()), log=_log(source))
    card.show()
    card.log_button().click()
    window = card.log_window()
    assert window is not None
    reads = len(source.since_calls) + len(source.tail_calls)

    card.dispose()

    assert not window.isVisible()
    assert len(source.since_calls) + len(source.tail_calls) == reads
