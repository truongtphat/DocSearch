"""``docsearch logs``: options, text and JSON output, exit codes, --follow and --folder (M13-T20).

Every log line is synthetic and written into the test's own app-data folder. The JSON keys are
compared with the Markdown tables of docs/cli-json.md (Logs sections). Lines of process 100 have
the program ``cli``, taken from its start-up line.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.logs_cmd import LevelChoice, Query, follow_entries
from docsearch.cli.output import ExitCode
from docsearch.common.logging import log_file_name
from docsearch.common.paths import LOGS_DIR_NAME
from docsearch.config.settings import Settings
from docsearch.domain.log_entry import LogEntry
from docsearch.services.container import build_container
from docsearch.services.logs import LogService
from tests.unit.cli.test_cli_json_schema import documented_fields, value_matches

DAY = date(2026, 12, 10)
OTHER_DAY = date(2026, 12, 9)
START = (
    "2026-12-10 08:00:00,000 [100] INFO docsearch.start: cli started: DocSearch 1.0, Python 3.12"
)
VIETNAMESE = "Đã mở tệp Hóa đơn mẫu"
ENTRY_KEYS = {"time", "pid", "program", "level", "logger", "message", "extra"}
TRACEBACK = [
    "Traceback (most recent call last):",
    '  File "synthetic.py", line 9, in run',
    "ValueError: synthetic value",
]


def _line(
    message: str,
    *,
    second: int = 1,
    level: str = "INFO",
    pid: int = 100,
    logger: str = "docsearch.search",
) -> str:
    return f"2026-12-10 09:00:{second:02d},123 [{pid}] {level} {logger}: {message}"


@pytest.fixture
def log_dir(isolated_data_dir: Path) -> Path:
    folder = isolated_data_dir / LOGS_DIR_NAME
    folder.mkdir(parents=True)
    return folder


def _write(folder: Path, text: str, day: date = DAY) -> Path:
    path = folder / log_file_name(day)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


@pytest.fixture
def day_file(log_dir: Path) -> Path:
    """A day with a start-up line, entries of four levels, a traceback and Vietnamese text."""
    text = "\n".join(
        [
            START,
            _line("Opened a synthetic folder", second=1),
            _line("Synthetic slow step", second=2, level="WARNING"),
            _line("Synthetic failure", second=3, level="ERROR"),
            *TRACEBACK,
            _line("Synthetic critical", second=4, level="CRITICAL", logger="docsearch.index"),
            _line(VIETNAMESE, second=5),
        ]
    )
    return _write(log_dir, text + "\n")


def _json(runner: CliRunner, *args: str) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads(runner.invoke(app, ["--json", "logs", *args]).stdout)
    return payload


def assert_documented(heading: str, data: dict[str, Any]) -> None:
    """The object has exactly the documented keys, each with the documented type."""
    documented = documented_fields(heading)
    assert set(data) == set(documented), f"{heading}: {sorted(data)} != {sorted(documented)}"
    for field, doc_type in documented.items():
        assert value_matches(data[field], doc_type), f"{heading}.{field}={data[field]!r}"


def test_help_lists_every_option(runner: CliRunner) -> None:
    result = runner.invoke(app, ["logs", "--help"])

    assert result.exit_code == ExitCode.OK
    for option in ("--day", "--level", "--lines", "--contains", "--follow", "--folder"):
        assert option in result.stdout


def test_text_lines_show_time_level_program_and_message(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", DAY.isoformat()])

    assert result.exit_code == ExitCode.OK
    lines = result.stdout.splitlines()
    assert lines[0] == "2026-12-10 08:00:00 INFO cli cli started: DocSearch 1.0, Python 3.12"
    assert lines[1] == "2026-12-10 09:00:01 INFO cli Opened a synthetic folder"
    assert lines[-1] == f"2026-12-10 09:00:05 INFO cli {VIETNAMESE}"


def test_extra_lines_are_indented_four_spaces(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", DAY.isoformat()])

    lines = result.stdout.splitlines()
    assert "2026-12-10 09:00:03 ERROR cli Synthetic failure" in lines
    assert f"    {TRACEBACK[0]}" in lines
    assert f"    {TRACEBACK[1]}" in lines
    assert f"    {TRACEBACK[2]}" in lines


def test_lines_shows_only_the_newest_entries_oldest_first(
    runner: CliRunner, day_file: Path
) -> None:
    result = runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--lines", "2"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.splitlines() == [
        "2026-12-10 09:00:04 CRITICAL cli Synthetic critical",
        f"2026-12-10 09:00:05 INFO cli {VIETNAMESE}",
    ]


def test_lines_zero_is_a_usage_error(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--lines", "0"])

    assert result.exit_code == ExitCode.USAGE
    assert result.stdout == ""


def test_lines_default_is_200(runner: CliRunner, log_dir: Path) -> None:
    text = "".join(_line(f"Synthetic entry {number}") + "\n" for number in range(250))
    _write(log_dir, text)

    payload = _json(runner, "--day", DAY.isoformat())

    assert len(payload["entries"]) == 200
    assert payload["entries"][-1]["message"] == "Synthetic entry 249"


def test_level_warning_keeps_warnings_and_worse(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--level", "warning")

    assert [entry["level"] for entry in payload["entries"]] == ["WARNING", "ERROR", "CRITICAL"]
    assert payload["level"] == "warning"


def test_level_error_keeps_errors_and_critical(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--level", "error")

    assert [entry["level"] for entry in payload["entries"]] == ["ERROR", "CRITICAL"]


def test_an_unknown_level_is_a_usage_error(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--level", "debug"])

    assert result.exit_code == ExitCode.USAGE


def test_contains_ignores_case_and_keeps_accents(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--contains", "TỆP")

    assert [entry["message"] for entry in payload["entries"]] == [VIETNAMESE]
    assert payload["contains"] == "TỆP"


def test_contains_finds_text_in_a_traceback(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--contains", "synthetic value")

    assert [entry["message"] for entry in payload["entries"]] == ["Synthetic failure"]


def test_vietnamese_text_is_printed_and_survives_a_round_trip(
    runner: CliRunner, day_file: Path
) -> None:
    text = runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--contains", "hóa đơn"])
    as_json = _json(runner, "--day", DAY.isoformat(), "--contains", "hóa đơn")

    assert text.exit_code == ExitCode.OK
    assert text.stdout == f"2026-12-10 09:00:05 INFO cli {VIETNAMESE}\n"
    assert as_json["entries"][0]["message"] == VIETNAMESE


def test_a_bad_day_is_a_usage_error(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", "10/12/2026"])

    assert result.exit_code == ExitCode.USAGE
    assert "YYYY-MM-DD" in result.stderr
    assert result.stdout == ""


def test_a_day_without_a_file_exits_five_with_a_message(runner: CliRunner, day_file: Path) -> None:
    result = runner.invoke(app, ["logs", "--day", OTHER_DAY.isoformat()])

    assert result.exit_code == ExitCode.NO_RESULTS
    assert result.stdout == ""
    assert "No log entries for 2026-12-09." in result.stderr


def test_json_of_a_day_without_entries_is_complete_and_exits_five(
    runner: CliRunner, day_file: Path
) -> None:
    result = runner.invoke(app, ["--json", "logs", "--day", OTHER_DAY.isoformat()])

    assert result.exit_code == ExitCode.NO_RESULTS
    payload = json.loads(result.stdout)
    assert payload["entries"] == []
    assert payload["end_offset"] == 0
    assert payload["day"] == "2026-12-09"


def test_default_day_is_today(runner: CliRunner, log_dir: Path) -> None:
    _write(log_dir, _line("Synthetic entry of today") + "\n", day=date.today())

    result = runner.invoke(app, ["logs"])

    assert result.exit_code == ExitCode.OK
    assert "Synthetic entry of today" in result.stdout


def test_json_has_the_documented_keys_and_values(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--level", "error")

    assert payload["schema_version"] == 1
    assert payload["day"] == "2026-12-10"
    assert payload["folder"].endswith(LOGS_DIR_NAME)
    assert payload["contains"] is None
    assert payload["end_offset"] == day_file.stat().st_size
    entry = payload["entries"][0]
    assert set(entry) == ENTRY_KEYS
    assert entry["time"] == "2026-12-10T09:00:03.123000"
    assert (entry["pid"], entry["program"], entry["logger"]) == (100, "cli", "docsearch.search")
    assert entry["extra"] == TRACEBACK


def test_json_keys_match_the_documented_tables(runner: CliRunner, day_file: Path) -> None:
    payload = _json(runner, "--day", DAY.isoformat(), "--contains", "synthetic")

    assert_documented("Logs: output", payload)
    assert payload["entries"], "the filter keeps synthetic entries"
    for entry in payload["entries"]:
        assert_documented("Logs: entry", entry)


def test_folder_prints_the_log_folder_and_ignores_other_options(
    runner: CliRunner, log_dir: Path
) -> None:
    result = runner.invoke(app, ["logs", "--folder", "--day", "not-a-day", "--lines", "0"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.strip() == str(log_dir)
    assert result.stderr == ""


def test_follow_prints_the_tail_then_the_lines_written_later(
    runner: CliRunner, day_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[float] = []

    def fake_sleep(seconds: float) -> None:
        calls.append(seconds)
        if len(calls) == 1:
            _append(day_file, _line("Synthetic line written later", second=9) + "\n")
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(time, "sleep", fake_sleep)

    result = runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--lines", "1", "--follow"])

    assert result.exit_code == ExitCode.OK
    assert result.stdout.splitlines() == [
        f"2026-12-10 09:00:05 INFO cli {VIETNAMESE}",
        "2026-12-10 09:00:09 INFO cli Synthetic line written later",
    ]
    assert calls == [1.0, 1.0]


def test_follow_json_prints_one_entry_object_per_line(
    runner: CliRunner, day_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stop_at_once(seconds: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(time, "sleep", stop_at_once)

    result = runner.invoke(
        app, ["--json", "logs", "--day", DAY.isoformat(), "--lines", "2", "--follow"]
    )

    assert result.exit_code == ExitCode.OK
    objects = [json.loads(line) for line in result.stdout.splitlines()]
    assert [data["level"] for data in objects] == ["CRITICAL", "INFO"]
    for data in objects:
        assert set(data) == ENTRY_KEYS


def test_follow_helper_passes_only_new_entries_and_waits_between_polls(log_dir: Path) -> None:
    path = _write(log_dir, _line("Synthetic first") + "\n")
    service = LogService(log_dir)
    query = Query(day=DAY, level=LevelChoice.ALL, contains=None)
    offset = service.tail(DAY).end_offset
    emitted: list[list[str]] = []
    waits: list[float] = []
    rounds = iter([True, True, False])

    def fake_sleep(seconds: float) -> None:
        waits.append(seconds)
        if len(waits) == 1:
            _append(path, _line("Synthetic second", second=2) + "\n")

    def emit(entries: Sequence[LogEntry]) -> None:
        emitted.append([entry.message for entry in entries])

    follow_entries(service, query, offset, emit, keep_going=lambda: next(rounds), sleep=fake_sleep)

    assert emitted == [["Synthetic second"]]
    assert waits == [1.0, 1.0]


def test_follow_helper_stops_when_keep_going_says_so(log_dir: Path) -> None:
    waits: list[float] = []

    follow_entries(
        LogService(log_dir),
        Query(day=DAY, level=LevelChoice.ERROR, contains=None),
        0,
        lambda entries: None,
        keep_going=lambda: False,
        sleep=waits.append,
    )

    assert waits == []


def test_building_the_container_does_not_create_the_log_folder(
    isolated_data_dir: Path, tmp_path: Path
) -> None:
    docs = tmp_path / "synthetic-docs"
    docs.mkdir()

    container = build_container(Settings(roots=(docs,)))

    assert isinstance(container.logs, LogService)
    assert not (isolated_data_dir / LOGS_DIR_NAME).exists()


def test_the_command_logs_its_name_and_never_its_arguments(
    runner: CliRunner, day_file: Path, isolated_data_dir: Path
) -> None:
    runner.invoke(app, ["logs", "--day", DAY.isoformat(), "--contains", "SECRET-WORDS-XYZ"])

    today_log = isolated_data_dir / LOGS_DIR_NAME / log_file_name(date.today())
    text = today_log.read_text(encoding="utf-8")
    assert "command: logs" in text
    assert "SECRET-WORDS-XYZ" not in text
