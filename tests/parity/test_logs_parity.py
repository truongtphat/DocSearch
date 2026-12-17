"""CLI and app parity for the log (M13-T24).

``docsearch logs --json`` and ``LogViewModel`` read the same synthetic daily log files through the
same ``LogService``. Every case is given once as command-line options and once as the view model's
state. For each case the ordered entries (time, process id, program, level, logger, message, extra)
and the empty result (exit 5 in the CLI, no rows in the view) must agree.

The view shows one line per entry, so the view side reads each row through ``select`` and takes
the whole entry from ``selected``. The expected values are never computed here: both sides are read
from their own output. All log lines are synthetic and written into a temporary app-data folder.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.logs_cmd import LevelChoice
from docsearch.cli.output import ExitCode
from docsearch.common.logging import log_file_name
from docsearch.common.paths import ENV_DATA_DIR, LOGS_DIR_NAME, logs_dir
from docsearch.gui.viewmodels.log_rows import LogDetail
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.services.log_parse import LevelFilter
from docsearch.services.logs import LogService
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.support.cli_env import ENV_CONFIG

DAY = date(2026, 12, 10)
OLDER_DAY = date(2026, 12, 3)
EMPTY_DAY = date(2026, 12, 11)
VIEW_TODAY = date(2026, 12, 12)
DEFAULT_LINES = 200
DAY_ENTRY_COUNT = 8

START_CLI = (
    "2026-12-10 08:00:00,000 [100] INFO docsearch.start: cli started: DocSearch 1.0, Python 3.12"
)
START_APP = (
    "2026-12-10 08:00:01,000 [200] INFO docsearch.start: "
    "desktop app started: DocSearch 1.0, Python 3.12"
)
DAY_LINES = (
    START_CLI,
    START_APP,
    "2026-12-10 09:00:01,123 [100] INFO docsearch.search: Opened a synthetic folder",
    "2026-12-10 09:00:02,123 [200] WARNING docsearch.index: Synthetic slow step",
    "2026-12-10 09:00:03,123 [100] ERROR docsearch.index: Synthetic failure",
    "Traceback (most recent call last):",
    '  File "synthetic.py", line 9, in run',
    "ValueError: synthetic value",
    "2026-12-10 09:00:04,123 [200] CRITICAL docsearch.index: Synthetic critical",
    "2026-12-10 09:00:05,123 [100] INFO docsearch.search: Đã mở tệp Hóa đơn mẫu",
    "2026-12-10 09:00:06,123 [200] INFO docsearch.search: Synthetic app step",
)
OLDER_LINES = (
    "2026-12-03 07:30:00,000 [300] INFO docsearch.start: cli started: DocSearch 1.0, Python 3.12",
    "2026-12-03 07:30:01,500 [300] INFO docsearch.search: Synthetic older entry",
    "2026-12-03 07:30:02,500 [300] WARNING docsearch.search: Synthetic older warning",
)

# The view model's level filter for each ``--level`` value.
LEVEL_FILTERS: dict[LevelChoice, LevelFilter] = {
    LevelChoice.ALL: "all",
    LevelChoice.WARNING: "warning",
    LevelChoice.ERROR: "error",
}

# (time, process id, program, level, logger, message, extra) of one entry.
EntryKey = tuple[datetime, int, str, str, str, str, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class Case:
    """One comparison: the CLI options, the view model state, and the expected empty result."""

    name: str
    cli: tuple[str, ...]
    day: date = DAY
    level: LevelChoice = LevelChoice.ALL
    contains: str | None = None
    lines: int = DEFAULT_LINES


CASES: tuple[Case, ...] = (
    Case("default", ("--day", DAY.isoformat())),
    Case("level-all", ("--day", DAY.isoformat(), "--level", "all"), level=LevelChoice.ALL),
    Case(
        "level-warning",
        ("--day", DAY.isoformat(), "--level", "warning"),
        level=LevelChoice.WARNING,
    ),
    Case("level-error", ("--day", DAY.isoformat(), "--level", "error"), level=LevelChoice.ERROR),
    Case(
        "contains-ignores-case",
        ("--day", DAY.isoformat(), "--contains", "SYNTHETIC"),
        contains="SYNTHETIC",
    ),
    Case(
        "contains-traceback-line",
        ("--day", DAY.isoformat(), "--contains", "synthetic value"),
        contains="synthetic value",
    ),
    Case(
        "contains-keeps-accents",
        ("--day", DAY.isoformat(), "--contains", "TỆP"),
        contains="TỆP",
    ),
    Case("lines-3", ("--day", DAY.isoformat(), "--lines", "3"), lines=3),
    Case("older-day", ("--day", OLDER_DAY.isoformat()), day=OLDER_DAY),
    Case("day-without-file", ("--day", EMPTY_DAY.isoformat()), day=EMPTY_DAY),
    Case(
        "combination",
        (
            "--day",
            DAY.isoformat(),
            "--level",
            "warning",
            "--contains",
            "synthetic",
            "--lines",
            "2",
        ),
        level=LevelChoice.WARNING,
        contains="synthetic",
        lines=2,
    ),
    Case(
        "error-with-traceback-text",
        ("--day", DAY.isoformat(), "--level", "error", "--contains", "value"),
        level=LevelChoice.ERROR,
        contains="value",
    ),
)


def _write_day(folder: Path, day: date, lines: tuple[str, ...]) -> None:
    text = "\n".join(lines) + "\n"
    (folder / log_file_name(day)).write_text(text, encoding="utf-8", newline="\n")


@pytest.fixture(scope="module", autouse=True)
def synthetic_logs(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """A temporary app-data folder with two synthetic days of log, for the CLI and the app."""
    data_dir = tmp_path_factory.mktemp("parity_logs") / "app-data"
    folder = data_dir / LOGS_DIR_NAME
    folder.mkdir(parents=True)
    _write_day(folder, DAY, DAY_LINES)
    _write_day(folder, OLDER_DAY, OLDER_LINES)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        yield


@pytest.fixture(scope="module")
def service(synthetic_logs: None) -> LogService:
    return LogService(logs_dir())


def _cli_key(item: dict[str, Any]) -> EntryKey:
    return (
        datetime.fromisoformat(str(item["time"])),
        int(item["pid"]),
        str(item["program"]),
        str(item["level"]),
        str(item["logger"]),
        str(item["message"]),
        tuple(str(line) for line in item["extra"]),
    )


def _view_key(detail: LogDetail) -> EntryKey:
    return (
        datetime.fromisoformat(detail.time),
        detail.pid,
        detail.program,
        detail.level,
        detail.logger,
        detail.message,
        detail.extra,
    )


def _cli_outcome(case: Case) -> tuple[tuple[EntryKey, ...], int]:
    """The entries of ``docsearch --json logs`` for the case, and its exit code."""
    result = CliRunner().invoke(app, ["--json", "logs", *case.cli])
    payload: dict[str, Any] = json.loads(result.stdout)
    entries = tuple(_cli_key(item) for item in payload["entries"])
    return entries, result.exit_code


def _view_outcome(service: LogService, case: Case) -> tuple[tuple[EntryKey, ...], int]:
    """The entries the Log tab shows for the case, and the exit code the CLI must give."""
    vm = LogViewModel(
        service,
        english_catalog(),
        runner=sync_runner,
        today=lambda: VIEW_TODAY,
        tail_limit=case.lines,
    )
    vm.set_day(case.day)
    vm.set_level(LEVEL_FILTERS[case.level])
    vm.set_contains(case.contains or "")
    assert vm.error is None, case.name
    entries: list[EntryKey] = []
    for row in vm.rows:
        vm.select(row.entry)
        detail = vm.selected
        assert detail is not None, f"{case.name}: row {row.entry} has no entry"
        entries.append(_view_key(detail))
    code = ExitCode.NO_RESULTS if not entries else ExitCode.OK
    return tuple(entries), code


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_cli_and_app_show_the_same_entries_and_exit_code(service: LogService, case: Case) -> None:
    cli_entries, cli_code = _cli_outcome(case)
    view_entries, view_code = _view_outcome(service, case)

    assert view_entries == cli_entries
    assert view_code == cli_code


def test_every_level_value_has_a_case() -> None:
    assert {case.level for case in CASES} == set(LevelChoice)


def test_the_cases_cover_entries_and_the_empty_day(service: LogService) -> None:
    """Without these the parity proves little: the default day must hold entries, and one case
    must come out empty."""
    default_entries, default_code = _cli_outcome(CASES[0])
    results = [_view_outcome(service, case)[1] for case in CASES]

    assert len(default_entries) == DAY_ENTRY_COUNT
    assert default_code == ExitCode.OK
    assert results.count(ExitCode.NO_RESULTS) >= 1
    assert _cli_outcome(next(c for c in CASES if c.name == "day-without-file"))[1] == (
        ExitCode.NO_RESULTS
    )


def test_the_empty_day_has_no_rows_in_the_app(service: LogService) -> None:
    empty_case = next(case for case in CASES if case.name == "day-without-file")

    entries, code = _view_outcome(service, empty_case)

    assert entries == ()
    assert code == ExitCode.NO_RESULTS


def test_case_names_are_unique() -> None:
    names = [case.name for case in CASES]
    assert len(names) == len(set(names))
