"""Main window hooks of the tray and the morning summary (M5-T09). Offscreen Qt.

The summary banner is read once when the window opens, and opening the problems (the "Cần xử lý"
card of the Overview, M14-T15) tells the tray that the current failures were seen.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.models import RunSummary
from docsearch.domain.status import Problem
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from docsearch.services.summary import MorningSummary
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_overview_page import FakeShell, _report

pytestmark = pytest.mark.gui


class FakeSummaryService:
    def __init__(self, summary: MorningSummary | None) -> None:
        self.summary = summary
        self.reads = 0

    def pending(self) -> MorningSummary | None:
        self.reads += 1
        return self.summary

    def mark_seen(self) -> None:
        pass


class FakeRuns:
    def recent_runs(self, limit: int = 20) -> tuple[RunSummary, ...]:
        return ()


class FakeProblems:
    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return ()

    def problem_count(self) -> int:
        return 0

    def retry(self, file_id: int) -> None:
        pass

    def retry_all(self) -> int:
        return 0


def _no_launch(args: object) -> None:
    raise AssertionError(f"the window must not start the indexer: {args!r}")


def _window(
    qtbot: QtBot,
    summary: SummaryViewModel | None = None,
    on_problems_opened: Callable[[], None] | None = None,
    with_overview: bool = False,
) -> MainWindow:
    catalog = english_catalog()
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(
        search,
        shell,
        catalog,
        activity=ActivityViewModel(status=FakeRuns(), runner=sync_runner),
        problems=ProblemsViewModel(service=FakeProblems(), runner=sync_runner),
        summary=summary,
        overview=OverviewViewModel(FakeShell(_report())) if with_overview else None,
        on_problems_opened=on_problems_opened,
    )
    qtbot.addWidget(window)
    window.show()
    return window


def test_the_summary_is_read_once_when_the_window_opens(qtbot: QtBot) -> None:
    service = FakeSummaryService(MorningSummary(runs=1, new=2, changed=0, deleted=0, failed=0))
    summary = SummaryViewModel(service, runner=sync_runner)

    window = _window(qtbot, summary=summary)

    banner = window.findChild(SummaryBanner)
    assert banner is not None
    assert not banner.isHidden()
    assert banner.label_text() == (
        "Last night: 2 new files, 0 updated, 0 removed, 0 could not be read"
    )
    assert service.reads == 1


def test_no_summary_service_means_no_banner_and_no_error(qtbot: QtBot) -> None:
    window = _window(qtbot, summary=None)

    assert window.isVisible()


def test_opening_the_activity_window_marks_the_problems_as_seen(qtbot: QtBot) -> None:
    opened: list[int] = []
    window = _window(qtbot, on_problems_opened=lambda: opened.append(1), with_overview=True)

    window._open_activity()

    assert opened == [1]
    window.close()
