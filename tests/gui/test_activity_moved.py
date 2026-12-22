"""Nothing the Activity tab showed is lost (M14-T15): the Overview has it all, the log is reachable.

The feature map of the Activity tab, one test per row: now, queue, runs, resources, problems, retry,
retry all, open folder, log, save for support. The whole main window is built over fakes; the
Overview is shown at 1366 x 768. File names, messages and folders are fictional.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QPushButton, QTableView
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import CurrentActivity, Problem, StatusReport
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.problems_vm import CARD_PAGE_SIZE, ProblemsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.attention_card import AttentionCard
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.main_window import TAB_OVERVIEW, TAB_SEARCH, MainWindow
from docsearch.gui.widgets.problem_list import ProblemListWidget
from docsearch.services.metrics import ResourceFigures
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_attention_card import FOLDER, FakeFiles
from tests.gui.test_log_vm import TODAY, FakeLogSource, entry
from tests.gui.test_status_widgets import FakeStatus, _problem, _reading, _shell

pytestmark = pytest.mark.gui

STARTED = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
MESSAGE_CLEAN = "Indexed folder"
MESSAGE_BAD = "Invoice file could not be read"
FIGURES = ResourceFigures(3, 300 * 1024 * 1024, None, 55, None)
SCREEN = (1366, 768)


class CountingStatus(FakeStatus):
    """The fake status service, counting the problem reads."""

    def __init__(
        self,
        report: StatusReport | None = None,
        runs: tuple[RunSummary, ...] = (),
        problems: list[Problem] | None = None,
    ) -> None:
        super().__init__(report, runs, problems)
        self.count_reads = 0

    def problem_count(self) -> int:
        self.count_reads += 1
        return super().problem_count()


class Window:
    """The main window of the test and the fakes it was built over."""

    def __init__(self, main: MainWindow, overview: OverviewViewModel, opened: list[int]) -> None:
        self.main = main
        self.overview = overview
        self.opened = opened

    def history(self) -> HistoryCard:
        card = self.main.findChild(HistoryCard)
        assert card is not None
        return card

    def attention(self) -> AttentionCard:
        card = self.main.findChild(AttentionCard)
        assert card is not None
        return card

    def listing(self) -> ProblemListWidget:
        listing = self.attention().findChild(ProblemListWidget)
        assert listing is not None
        return listing


def _window(
    qtbot: QtBot,
    status: CountingStatus,
    *,
    files: FakeFiles | None = None,
    on_save: Callable[[], None] | None = None,
) -> Window:
    catalog = english_catalog()
    opened: list[int] = []
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    shell = _shell(status)
    overview = OverviewViewModel(shell)
    log_source = FakeLogSource({TODAY: [entry(1, MESSAGE_CLEAN), entry(2, MESSAGE_BAD)]})
    main = MainWindow(
        search,
        shell,
        catalog,
        activity=ActivityViewModel(status, runner=sync_runner, resources=lambda: FIGURES),
        problems=ProblemsViewModel(
            status, runner=sync_runner, page_size=CARD_PAGE_SIZE, files=files
        ),
        log=LogViewModel(
            log_source, catalog, runner=sync_runner, today=lambda: TODAY, folder=FOLDER
        ),
        on_save_logs=on_save,
        overview=overview,
        on_problems_opened=lambda: opened.append(1),
    )
    qtbot.addWidget(main)
    main.resize(*SCREEN)
    main.show()
    return Window(main, overview, opened)


def _status(
    report: StatusReport | None = None,
    problems: list[Problem] | None = None,
) -> CountingStatus:
    run = RunSummary(
        kind=RunKind.WATCH, started=STARTED, finished=STARTED, new=25, changed=3, deleted=2
    )
    current = CurrentActivity(path=FOLDER / "HD_mau_001.pdf", page=3, page_count=6)
    return CountingStatus(
        _reading(current=current) if report is None else report,
        runs=(run,),
        problems=problems,
    )


def test_now_queue_and_the_run_history_are_on_the_overview(qtbot: QtBot) -> None:
    window = _window(qtbot, _status())
    window.main.show_tab(TAB_OVERVIEW)
    history = window.history()

    assert history.isVisibleTo(window.main)
    assert history.now_text() == "Now: HD_mau_001.pdf, page 3 of 6"
    assert history.queue_text() == "Pages waiting to be read: 35,819"
    assert history.run_row_count() == 1
    assert history._runs.item(0, 2).text() == "25"
    assert history._runs.horizontalHeaderItem(2).text() == "New"


def test_memory_and_processor_lines_are_on_the_overview(qtbot: QtBot) -> None:
    window = _window(qtbot, _status())
    window.main.show_tab(TAB_OVERVIEW)

    assert window.history().resource_texts() == (
        "DocSearch uses 300 MB of memory",
        "This computer: 55% of memory in use",
    )


def test_the_problems_retry_retry_all_and_open_folder_are_on_the_overview(qtbot: QtBot) -> None:
    status = _status(problems=[_problem(1), _problem(2), _problem(3, with_row=False)])
    files = FakeFiles({_problem(1).path})
    window = _window(qtbot, status, files=files)
    window.main.show_tab(TAB_OVERVIEW)
    listing = window.listing()

    assert listing.row_count == 3
    listing.retry_buttons()[1].click()
    assert status.retried == [2]
    listing.open_buttons()[0].click()
    assert files.calls == [(_problem(1).path, 1, True)]
    (retry_all,) = [
        button for button in listing.findChildren(QPushButton) if button.text() == "Retry all"
    ]
    retry_all.click()
    assert status.retry_all_calls == 1


def test_the_problems_tile_hook_opens_the_overview_at_the_problem_card(qtbot: QtBot) -> None:
    window = _window(qtbot, _status(problems=[_problem(1)]))
    window.main.show_tab(TAB_SEARCH)

    window.main.open_activity()

    assert window.main.current_tab() == TAB_OVERVIEW
    assert window.attention().isVisibleTo(window.main)
    assert window.opened == [1]


def test_the_log_and_save_for_support_are_reachable_from_the_overview(qtbot: QtBot) -> None:
    saved: list[None] = []
    window = _window(qtbot, _status(), on_save=lambda: saved.append(None))
    window.main.show_tab(TAB_OVERVIEW)

    window.history().log_button().click()
    log_window = window.history().log_window()

    assert log_window is not None
    assert log_window.isVisible()
    assert log_window.log_view()._vm.rows[1].message == MESSAGE_BAD
    (save,) = [b for b in log_window.findChildren(QPushButton) if b.text() == "Save for support"]
    save.click()
    assert saved == [None]


def test_the_log_opens_from_the_overview_with_an_empty_index(qtbot: QtBot) -> None:
    empty = StatusReport(indexed=False)
    window = _window(qtbot, _status(report=empty))
    window.main.show_tab(TAB_OVERVIEW)

    assert window.history().isVisibleTo(window.main)
    window.history().log_button().click()

    log_window = window.history().log_window()
    assert log_window is not None
    assert log_window.isVisible()
    assert [row.message for row in log_window.log_view()._vm.rows] == [MESSAGE_CLEAN, MESSAGE_BAD]


def test_nothing_is_read_while_the_overview_is_hidden(qtbot: QtBot) -> None:
    status = _status(problems=[_problem(1)])
    window = _window(qtbot, status)
    window.main.show_tab(TAB_OVERVIEW)
    history = window.history()
    assert history._timer.isActive()
    runs_shown = status.run_reads
    problems_shown = status.count_reads

    window.main.show_tab(TAB_SEARCH)
    QCoreApplication.processEvents()

    assert not history._timer.isActive()
    assert not history._resource_timer.isActive()
    assert status.run_reads == runs_shown
    assert status.count_reads == problems_shown


def test_the_overview_at_1366_by_768_has_no_inner_scroll_bar_in_its_tables(qtbot: QtBot) -> None:
    rows = [_problem(number) for number in range(1, 13)]
    window = _window(qtbot, _status(problems=rows))
    window.main.show_tab(TAB_OVERVIEW)
    qtbot.waitExposed(window.main)

    table = window.listing().findChild(QTableView)
    runs = window.history()._runs
    assert table is not None
    assert window.listing().row_count == CARD_PAGE_SIZE == 10
    assert table.verticalScrollBar().maximum() == 0
    assert runs.verticalScrollBar().maximum() == 0
    assert window.main.size().width() == SCREEN[0]
    assert window.main.size().height() == SCREEN[1]
