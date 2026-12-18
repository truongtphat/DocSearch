"""Background visibility in the window (M5-T07): status bar, activity window, problem list,
banner and controls. Qt is offscreen; the view models are real, the service is a fake.

Each test named ``test_req_<row>`` checks one row of "Background work is always visible" in
requirements/DocSearch.md (the rows the desktop app shows; tray, notification and morning
summary are M5-T09). The gate maps these names to the requirement.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import DaemonActivity, FailureReason, FileState, RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import CurrentActivity, OcrProgress, Problem, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import CachedStatus, ShellViewModel
from docsearch.gui.views.activity_page import ActivityPage
from docsearch.gui.widgets.problem_list import ProblemListWidget
from docsearch.gui.widgets.status_bar import StatusBar
from docsearch.jobs.control import OcrRunState
from docsearch.services.daemon import DaemonState
from docsearch.services.metrics import ResourceFigures
from tests.gui.search_fakes import FakeSearchService, english_catalog, sync_runner

STARTED = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
FOLDER = Path("Synthetic")


class FakeStatus:
    """A status service stand-in: one report, a run history and a list of problems."""

    def __init__(
        self,
        report: StatusReport | None = None,
        runs: tuple[RunSummary, ...] = (),
        problems: list[Problem] | None = None,
    ) -> None:
        self.report = StatusReport(indexed=True) if report is None else report
        self.runs = runs
        self.problem_rows: list[Problem] = [] if problems is None else problems
        self.pauses: list[str] = []
        self.retried: list[int] = []
        self.retry_all_calls = 0
        self.snapshot_calls = 0
        self.run_reads = 0

    def snapshot(self) -> StatusReport:
        self.snapshot_calls += 1
        return self.report

    def pause_ocr(self) -> OcrRunState:
        self.pauses.append("pause")
        self.report = _with_paused(self.report, paused=True)
        return OcrRunState.PAUSED

    def resume_ocr(self) -> OcrRunState:
        self.pauses.append("resume")
        self.report = _with_paused(self.report, paused=False)
        return OcrRunState.RUN

    def recent_runs(self, limit: int = 20) -> tuple[RunSummary, ...]:
        self.run_reads += 1
        return self.runs[:limit]

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return tuple(self.problem_rows[offset : offset + limit])

    def problem_count(self) -> int:
        return len(self.problem_rows)

    def retry(self, file_id: int) -> None:
        self.retried.append(file_id)

    def retry_all(self) -> int:
        self.retry_all_calls += 1
        return len(self.problem_rows)


def _with_paused(report: StatusReport, *, paused: bool) -> StatusReport:
    return replace(report, ocr=replace(report.ocr, paused=paused))


def _reading(
    *,
    done: int = 12_480,
    total: int = 48_300,
    rate: float | None = 1.0,
    eta: int | None = 14 * 3600,
    current: CurrentActivity | None = None,
) -> StatusReport:
    return StatusReport(
        indexed=True,
        files_by_state={FileState.OCR_PENDING: 3},
        ocr=OcrProgress(
            done=done,
            total=total,
            running=1,
            pages_per_minute=rate,
            eta_seconds=eta,
        ),
        step=DaemonActivity.READING,
        current=current,
    )


class FakeProcess:
    """A process that never exits on its own; stands in for ``docsearch index --daemon``."""

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Nothing to end in a test."""


def _indexer(
    state: Callable[[], DaemonState],
    launches: list[str],
    wakes: list[bool],
) -> IndexerProcess:
    def launch(args: object) -> FakeProcess:
        launches.append("started")
        return FakeProcess()

    return IndexerProcess(
        launcher=launch,
        state=state,
        stop=lambda: None,
        wake=lambda: wakes.append(True),
        sleep=lambda _seconds: None,
        clock=lambda: 0.0,
    )


def _catalog() -> Catalog:
    return english_catalog()


def _shell(
    status: FakeStatus,
    daemon: DaemonState = DaemonState.RUNNING,
    launches: list[str] | None = None,
    wakes: list[bool] | None = None,
) -> ShellViewModel:
    indexer = _indexer(
        lambda: daemon,
        [] if launches is None else launches,
        [] if wakes is None else wakes,
    )
    shell = ShellViewModel(
        status=status,  # type: ignore[arg-type]  # duck-typed fake of StatusService
        indexer=indexer,
        runner=sync_runner,
    )
    shell.refresh()  # the first read, as the app does on its first poll
    return shell


def _bar(
    qtbot: QtBot, status: FakeStatus, daemon: DaemonState = DaemonState.RUNNING
) -> tuple[StatusBar, ShellViewModel, list[str], list[bool]]:
    launches: list[str] = []
    wakes: list[bool] = []
    shell = _shell(status, daemon, launches, wakes)
    bar = StatusBar(shell, _catalog())
    qtbot.addWidget(bar)
    return bar, shell, launches, wakes


def test_req_status_bar_shows_activity_progress_and_time_left(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, _launches, _wakes = _bar(qtbot, status)

    assert bar.status_text() == (
        "Reading scanned documents: 12,480 of 48,300 pages, about 14 hours left"
    )
    assert not bar._progress.isHidden()
    assert bar._progress.value() == 258


def test_req_status_bar_leaves_out_the_time_left_without_a_rate(qtbot: QtBot) -> None:
    status = FakeStatus(_reading(rate=None, eta=None))
    bar, _shell, _launches, _wakes = _bar(qtbot, status)

    assert bar.status_text() == "Reading scanned documents: 12,480 of 48,300 pages"
    assert bar.label.toolTip() == bar.status_text()


def test_req_status_bar_says_when_the_indexer_is_stopped_and_offers_start(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, launches, _wakes = _bar(qtbot, status, daemon=DaemonState.STOPPED)

    assert bar.status_text().startswith("The indexer is stopped")
    assert not bar._pause.isHidden()  # M14-T06 locator edit: the one footer button is Resume
    assert bar._pause.isEnabled()
    assert bar._pause.property("primary") is True
    bar._pause.click()
    assert launches == ["started"]


def test_controls_stay_in_place_and_grey_out_when_not_offered(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, _launches, _wakes = _bar(qtbot, status, daemon=DaemonState.IDLE)

    # M14-T06: Start and Update now left the footer row; they are in the ⋯ menu (locator and
    # assertion edit: the footer has no Start button, so only the menu entry can be greyed out).
    assert not bar.menu.start_action.isEnabled()
    assert bar._pause.isEnabled()
    assert bar.menu.update_action.isEnabled()


def test_resume_is_highlighted_while_ocr_is_paused(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, _launches, _wakes = _bar(qtbot, status)
    assert bar._pause.property("primary") is not True

    bar._pause.click()

    assert bar.pause_button_text() == "Resume"
    assert bar._pause.property("primary") is True


def test_req_pause_resume_toggles_ocr_through_the_view_model(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, _launches, _wakes = _bar(qtbot, status)
    assert bar.pause_button_text() == "Pause"

    bar._pause.click()
    assert status.pauses == ["pause"]
    assert bar.pause_button_text() == "Resume"
    assert bar.status_text().startswith("Paused: 12,480 of 48,300")

    bar._pause.click()
    assert status.pauses == ["pause", "resume"]
    assert bar.pause_button_text() == "Pause"


def test_req_update_now_wakes_a_running_indexer(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, launches, wakes = _bar(qtbot, status, daemon=DaemonState.IDLE)

    bar.menu.update_action.trigger()  # M14-T06 locator edit: Update now is in the ⋯ menu

    assert wakes == [True]
    assert launches == []


def test_req_update_now_starts_a_stopped_indexer(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    bar, _shell, launches, wakes = _bar(qtbot, status, daemon=DaemonState.STOPPED)

    bar.menu.update_action.trigger()  # M14-T06 locator edit: Update now is in the ⋯ menu

    assert launches == ["started"]
    assert wakes == []


def test_req_activity_window_shows_now_queue_and_run_history(qtbot: QtBot) -> None:
    current = CurrentActivity(path=FOLDER / "HD_mau_001.pdf", page=3, page_count=6)
    run = RunSummary(
        kind=RunKind.WATCH, started=STARTED, finished=STARTED, new=25, changed=3, deleted=2
    )
    status = FakeStatus(_reading(current=current), runs=(run,))
    shell = _shell(status)
    activity = ActivityViewModel(status, runner=sync_runner)
    problems = ProblemsViewModel(status, runner=sync_runner)
    window = ActivityPage(shell, activity, problems, _catalog())
    qtbot.addWidget(window)

    window.show()

    assert window.now_text() == "Now: HD_mau_001.pdf, page 3 of 6"
    assert window.queue_text() == "Pages waiting to be read: 35,819"
    assert window.run_row_count() == 1
    assert window._runs.item(0, 2).text() == "25"
    window.hide()


def test_req_activity_window_reads_history_only_while_visible(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    shell = _shell(status)
    activity = ActivityViewModel(status, runner=sync_runner)
    problems = ProblemsViewModel(status, runner=sync_runner)
    window = ActivityPage(shell, activity, problems, _catalog())
    qtbot.addWidget(window)
    reads_before_show = status.run_reads

    assert reads_before_show == 0
    window.show()
    assert window._timer.isActive()
    window.hide()

    assert not window._timer.isActive()
    assert status.run_reads == 1


def _problem(number: int, *, with_row: bool = True) -> Problem:
    return Problem(
        file_id=number if with_row else None,
        path=FOLDER / f"HD_mau_{number:03}.pdf",
        reason=FailureReason.ENCRYPTED,
    )


def test_req_problem_list_shows_plain_reason_and_retry(qtbot: QtBot) -> None:
    status = FakeStatus(
        problems=[_problem(1), _problem(2), _problem(3, with_row=False)],
    )
    problems = ProblemsViewModel(status, runner=sync_runner)
    widget = ProblemListWidget(problems, _catalog())
    qtbot.addWidget(widget)

    widget.refresh()

    assert widget.row_count == 3
    assert widget._model.data(widget._model.index(0, 0)) == "Password protected"
    assert str(widget._model.data(widget._model.index(0, 1))).endswith("HD_mau_001.pdf")
    buttons = widget.retry_buttons()
    assert [button.text() for button in buttons] == ["Retry", "Retry"]
    buttons[1].click()
    assert status.retried == [2]


def test_req_problem_list_retry_all_requeues_and_reloads(qtbot: QtBot) -> None:
    status = FakeStatus(problems=[_problem(1), _problem(2)])
    problems = ProblemsViewModel(status, runner=sync_runner)
    widget = ProblemListWidget(problems, _catalog())
    qtbot.addWidget(widget)
    widget.refresh()

    retry_all = widget.findChildren(QPushButton)
    (button,) = [item for item in retry_all if item.text() == "Retry all"]
    button.click()

    assert status.retry_all_calls == 1
    assert widget.row_count == 2


def test_req_banner_follows_the_shell_status(qtbot: QtBot) -> None:
    status = FakeStatus(_reading())
    shell = _shell(status)
    shell.refresh()
    search = SearchViewModel(
        service=FakeSearchService(),  # type: ignore[arg-type]  # duck-typed fake of SearchService
        status=CachedStatus(shell),
        index_exists=lambda: True,
        catalog=_catalog(),
        runner=sync_runner,
    )
    reads_before = status.snapshot_calls

    search.refresh_summary()

    assert search.incomplete_banner == (
        "Index incomplete: 3 files are not fully read yet, so some text may be missing "
        "from the results."
    )
    assert status.snapshot_calls == reads_before  # the banner did not read the index again


def test_req_per_file_status_says_not_fully_read_yet() -> None:
    assert _catalog().t("bucket.ocr_pending") == "Not fully read yet"


def test_activity_page_shows_memory_and_processor_use_while_visible(qtbot: QtBot) -> None:
    # M10-T07: what DocSearch uses and how busy the PC is, read only while the page is shown.
    status = FakeStatus(_reading())
    figures = iter(
        [
            ResourceFigures(3, 300 * 1024 * 1024, None, 55, None),
            ResourceFigures(3, 310 * 1024 * 1024, 8.2, 56, 30.4),
        ]
    )
    activity = ActivityViewModel(status, runner=sync_runner, resources=lambda: next(figures))
    window = ActivityPage(
        _shell(status), activity, ProblemsViewModel(status, runner=sync_runner), _catalog()
    )
    qtbot.addWidget(window)

    window.show()
    first = window.resource_texts()
    window._resource_timer.timeout.emit()
    second = window.resource_texts()
    window.hide()

    assert first == ("DocSearch uses 300 MB of memory", "This computer: 55% of memory in use")
    assert second == (
        "DocSearch uses 310 MB of memory and 8% of the processor",
        "This computer: 56% of memory in use, processor 30% busy",
    )
    assert not window._resource_timer.isActive()
