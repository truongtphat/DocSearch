"""Plain-words background status (M5-T07): the status line per state, time words, run rows.

No Qt: these are view-model tests. The catalog is the English one, so the words are checked.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import DaemonActivity, RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import CurrentActivity, OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import (
    RUN_LIMIT,
    ActivityViewModel,
    activity_now,
    format_eta,
    format_memory,
    progress_value,
    queue_pages,
    resource_lines,
    run_rows,
    status_line,
)
from docsearch.services.daemon import DaemonState
from docsearch.services.metrics import ResourceFigures
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner

STARTED = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
DONE_DAY = 12_480
TOTAL_PAGES = 48_300
FOURTEEN_HOURS = 14 * 3600


def _report(
    *,
    done: int = 0,
    total: int = 0,
    running: int = 0,
    paused: bool = False,
    rate: float | None = None,
    eta: int | None = None,
    step: DaemonActivity | None = None,
    current: CurrentActivity | None = None,
    indexed: bool = True,
) -> StatusReport:
    return StatusReport(
        indexed=indexed,
        ocr=OcrProgress(
            done=done,
            total=total,
            running=running,
            paused=paused,
            pages_per_minute=rate,
            eta_seconds=eta,
        ),
        step=step,
        current=current,
    )


def _catalog() -> Catalog:
    return english_catalog()


def test_idle_when_every_page_is_read() -> None:
    line = status_line(_report(done=5, total=5), DaemonState.IDLE, _catalog())

    assert line.text_key == "status.idle"
    assert line.progress is None  # the bar is hidden when nothing is left to read
    assert line.can_pause is True
    assert line.paused is False
    assert line.can_start is False


def test_stopped_indexer_offers_start_and_says_so() -> None:
    line = status_line(_report(done=1, total=4), DaemonState.STOPPED, _catalog())

    assert line.text_key == "status.indexer_stopped"
    assert line.can_start is True


def test_no_index_yet_is_a_first_run_message_with_start_when_stopped() -> None:
    line = status_line(StatusReport(indexed=False), DaemonState.STOPPED, _catalog())

    assert line.text_key == "status.first_index"
    assert line.can_start is True


def test_scanning_is_shown_before_reading() -> None:
    line = status_line(
        _report(done=1, total=10, step=DaemonActivity.SCANNING), DaemonState.RUNNING, _catalog()
    )

    assert line.text_key == "status.scanning"


def test_reading_shows_counts_progress_and_the_time_left() -> None:
    report = _report(
        done=DONE_DAY, total=TOTAL_PAGES, rate=2.0, eta=FOURTEEN_HOURS, step=DaemonActivity.READING
    )

    line = status_line(report, DaemonState.RUNNING, _catalog())
    text = _catalog().t(line.text_key, **line.params)

    assert text == "Reading scanned documents: 12,480 of 48,300 pages, about 14 hours left"
    assert line.progress == pytest.approx(DONE_DAY / TOTAL_PAGES)
    assert line.eta_text == "about 14 hours"
    assert line.can_pause is True
    assert line.paused is False


def test_reading_without_a_rate_has_no_time_left_and_never_says_zero() -> None:
    report = _report(done=3, total=10, rate=None, eta=None)

    line = status_line(report, DaemonState.RUNNING, _catalog())
    text = _catalog().t(line.text_key, **line.params)

    assert line.text_key == "status.reading_no_eta"
    assert line.eta_text is None
    assert text == "Reading scanned documents: 3 of 10 pages"


def test_paused_reading_says_paused_and_offers_resume() -> None:
    report = _report(done=2, total=10, paused=True, rate=1.0, eta=600)

    line = status_line(report, DaemonState.RUNNING, _catalog())

    assert line.text_key == "status.paused"
    assert line.paused is True
    assert line.can_pause is True


def test_paused_with_nothing_left_is_idle_and_still_offers_resume() -> None:
    line = status_line(_report(done=4, total=4, paused=True), DaemonState.RUNNING, _catalog())

    assert line.text_key == "status.idle"
    assert line.paused is True


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "less than a minute"),
        (89, "less than a minute"),
        (90, "about 2 minutes"),
        (45 * 60, "about 45 minutes"),
        (90 * 60, "about 2 hours"),
        (FOURTEEN_HOURS, "about 14 hours"),
        (48 * 3600, "about 2 days"),
        (3 * 86400, "about 3 days"),
    ],
)
def test_time_left_is_written_in_words(seconds: int, expected: str) -> None:
    assert format_eta(seconds, _catalog()) == expected


def test_progress_bar_value_is_scaled_and_clamped() -> None:
    assert progress_value(None) == 0
    assert progress_value(0.5) == 500
    assert progress_value(1.7) == 1000
    assert progress_value(-0.2) == 0


def test_now_names_the_file_and_page() -> None:
    current = CurrentActivity(path=Path("Synthetic") / "HD_mau_001.pdf", page=3, page_count=6)

    assert activity_now(_report(current=current), _catalog()) == (
        "Now: HD_mau_001.pdf, page 3 of 6"
    )


def test_now_without_a_page_count_names_only_the_page() -> None:
    current = CurrentActivity(path=Path("Synthetic") / "HD_mau_001.pdf", page=3)

    assert activity_now(_report(current=current), _catalog()) == "Now: HD_mau_001.pdf, page 3"


def test_now_says_scanning_or_nothing_when_no_page_is_held() -> None:
    assert activity_now(_report(step=DaemonActivity.SCANNING), _catalog()).startswith(
        "Checking the folders"
    )
    assert activity_now(_report(), _catalog()) == "Nothing is being read right now"


def test_queue_leaves_out_the_pages_a_worker_holds() -> None:
    report = _report(done=2, total=10, running=1)

    assert queue_pages(report) == 7


def test_run_rows_show_kind_time_and_counters() -> None:
    run = RunSummary(
        kind=RunKind.WATCH, started=STARTED, finished=STARTED, new=1, changed=2, deleted=3, failed=4
    )

    (row,) = run_rows((run,), _catalog())

    assert row == (
        "Automatic update",
        STARTED.astimezone().strftime("%Y-%m-%d %H:%M"),
        "1",
        "2",
        "3",
        "4",
    )


class FakeRunSource:
    """Returns a fixed history and records how it was asked."""

    def __init__(self, runs: tuple[RunSummary, ...]) -> None:
        self.runs = runs
        self.limits: list[int] = []

    def recent_runs(self, limit: int = RUN_LIMIT) -> tuple[RunSummary, ...]:
        self.limits.append(limit)
        return self.runs[:limit]


def test_run_history_is_read_through_the_runner_and_announced() -> None:
    run = RunSummary(kind=RunKind.MANUAL, started=STARTED)
    source = FakeRunSource((run,))
    model = ActivityViewModel(source, runner=sync_runner)
    seen: list[int] = []
    model.subscribe(lambda: seen.append(len(model.runs)))

    model.refresh()

    assert model.runs == (run,)
    assert source.limits == [RUN_LIMIT]
    assert seen == [1]


def test_a_run_history_read_in_flight_is_not_doubled() -> None:
    runner = DeferredRunner()
    source = FakeRunSource(())
    model = ActivityViewModel(source, runner=runner)

    model.refresh()
    model.refresh()

    assert len(runner.jobs) == 1
    runner.run_at(0)
    model.refresh()
    assert len(runner.jobs) == 1


# --- Resources tile (M10-T07) ------------------------------------------------------------

_MB = 1024 * 1024


def _figures(cpu: float | None, machine_cpu: float | None) -> ResourceFigures:
    return ResourceFigures(
        processes=3,
        memory_bytes=212 * _MB,
        cpu_percent=cpu,
        machine_memory_percent=63,
        machine_cpu_percent=machine_cpu,
    )


@pytest.mark.parametrize(
    ("size", "text"),
    [(0, "0 MB"), (212 * _MB, "212 MB"), (1023 * _MB, "1,023 MB"), (1331 * _MB, "1.3 GB")],
)
def test_memory_is_written_in_mb_then_gb(size: int, text: str) -> None:
    assert format_memory(size) == text


def test_resource_lines_give_memory_and_processor_shares() -> None:
    lines = resource_lines(_figures(12.4, 41.0), english_catalog())

    assert lines == (
        "DocSearch uses 212 MB of memory and 12% of the processor",
        "This computer: 63% of memory in use, processor 41% busy",
    )


def test_first_resource_lines_give_memory_only() -> None:
    lines = resource_lines(_figures(None, None), english_catalog())

    assert lines == ("DocSearch uses 212 MB of memory", "This computer: 63% of memory in use")


def test_resource_lines_without_figures_say_so() -> None:
    assert resource_lines(None, english_catalog()) == (
        "Memory and processor figures are not available",
        "",
    )


def test_resource_refresh_reads_through_the_runner_and_notifies() -> None:
    reads: list[int] = []

    def read() -> ResourceFigures:
        reads.append(1)
        return _figures(5.0, 20.0)

    runner = DeferredRunner()
    vm = ActivityViewModel(FakeRunSource(()), runner=runner, resources=read)
    seen: list[int] = []
    vm.subscribe_resources(lambda: seen.append(1))

    vm.refresh_resources()
    vm.refresh_resources()  # a read in flight is not doubled
    runner.run_at(0)

    assert vm.shows_resources
    assert reads == [1]
    assert seen == [1]
    assert vm.resources == _figures(5.0, 20.0)


def test_without_a_monitor_no_resources_are_shown_or_read() -> None:
    vm = ActivityViewModel(FakeRunSource(()), runner=sync_runner)

    vm.refresh_resources()

    assert not vm.shows_resources
    assert vm.resources is None
