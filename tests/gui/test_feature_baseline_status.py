"""Feature baseline, part 4 (M14-T23): overview numbers, activity history, problems and retry, log
view.

The overview numbers are checked against the real ``status`` command on set A. The problem list
uses a fixed fake; the log view reads a synthetic daily log file. Features are reached through
``baseline_locators``.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.logging import log_file_name
from docsearch.domain.enums import FailureReason
from docsearch.domain.status import Problem, StatusReport
from docsearch.gui.viewmodels.background import run_now
from tests.gui.baseline_locators import locate
from tests.gui.baseline_support import indexed, world  # noqa: F401 - pytest fixtures and helpers from baseline_support
from tests.gui.parity_support import (
    World,
)
from tests.gui.search_fakes import (
    english_catalog,
)

pytestmark = pytest.mark.gui


pytestmark = pytest.mark.gui


overview_of = locate("overview_numbers")


report_to_dict = locate("status_cli")


run_rows = locate("activity_run_rows")


ActivityViewModel = locate("activity_vm")


ProblemsViewModel = locate("problems_vm")


LogViewModel = locate("log_vm")


LogService = locate("log_service")


StatusService = locate("status_service")


TODAY = date(2026, 12, 18)


LOG_LINES = (
    "2026-12-18 09:00:00,000 [7] INFO docsearch.start: Indexed folder",
    "2026-12-18 09:01:00,000 [7] WARNING docsearch.ocr: Page could not be read",
    "2026-12-18 09:02:00,000 [7] ERROR docsearch.index: File could not be indexed",
)


# --- preview -------------------------------------------------------------------------------


def test_overview_numbers_equal_status(indexed: World) -> None:  # noqa: F811 - pytest fixture from baseline_support
    """The Overview numbers come from the same report as ``docsearch --json status``."""
    result = CliRunner().invoke(app, ["--json", "status"])
    assert result.exit_code == ExitCode.OK
    data = json.loads(result.stdout)
    report = StatusService().snapshot()
    overview = overview_of(report)

    assert data["indexed"] is True
    assert overview.indexed is True
    assert overview.files == sum(data["files_by_kind"].values())
    assert overview.pages == data["pages"]
    assert overview.problems == sum(data["failures_by_reason"].values())
    assert overview.files > 0
    assert overview.pages > 0
    assert report_to_dict(report)["pages"] == data["pages"]


def test_activity_history_is_the_runs_table(indexed: World) -> None:  # noqa: F811 - pytest fixture from baseline_support
    activity = ActivityViewModel(StatusService(), runner=run_now)
    activity.refresh()

    runs = activity.runs
    assert len(runs) >= 1
    rows = run_rows(runs, english_catalog())
    assert len(rows) == len(runs)
    assert all(len(row) > 0 for row in rows)


def test_problems_by_reason_bars_and_total() -> None:
    report = StatusReport(
        indexed=True,
        failures_by_reason={FailureReason.LOCKED: 3, FailureReason.CORRUPT: 1},
    )
    overview = overview_of(report)
    assert overview.problems == 4
    assert overview.by_reason[0] == (FailureReason.LOCKED, 3)
    assert overview.by_reason[1] == (FailureReason.CORRUPT, 1)
    assert overview.more_reasons == 0


# --- problems: retry -----------------------------------------------------------------------


class FakeProblemSource:
    """Holds the failed files; ``retry`` removes one, ``retry_all`` removes them all."""

    def __init__(self, count: int) -> None:
        self.rows = [
            Problem(
                file_id=number,
                path=Path("Synthetic") / f"HD_mau_{number:03}.pdf",
                reason=FailureReason.LOCKED,
            )
            for number in range(1, count + 1)
        ]
        self.retried: list[int] = []
        self.retry_all_calls = 0

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        return tuple(self.rows[offset : offset + limit])

    def problem_count(self) -> int:
        return len(self.rows)

    def retry(self, file_id: int) -> None:
        self.retried.append(file_id)
        self.rows = [row for row in self.rows if row.file_id != file_id]

    def retry_all(self) -> int:
        self.retry_all_calls += 1
        count = len(self.rows)
        self.rows = []
        return count


def test_retry_and_retry_all_of_the_problem_list() -> None:
    source = FakeProblemSource(count=3)
    problems = ProblemsViewModel(source, runner=run_now)
    problems.refresh()
    assert problems.current.total == 3

    problems.retry(2)
    assert source.retried == [2]
    assert problems.current.total == 2

    problems.retry_all()
    assert source.retry_all_calls == 1
    assert problems.current.total == 0


# --- log view ------------------------------------------------------------------------------


def test_log_view_rows_and_level_filter(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    folder.mkdir()
    (folder / log_file_name(TODAY)).write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")
    log = LogViewModel(LogService(folder), english_catalog(), runner=run_now, today=lambda: TODAY)
    log.refresh()

    assert [row.level for row in log.rows] == ["INFO", "WARNING", "ERROR"]
    assert log.rows[0].message == "Indexed folder"

    log.set_level("warning")
    assert [row.level for row in log.rows] == ["WARNING", "ERROR"]
    log.set_level("error")
    assert [row.level for row in log.rows] == ["ERROR"]
