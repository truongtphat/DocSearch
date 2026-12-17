"""``docsearch retry``: help, PATH and --all, counts, JSON, exit codes and output (M13-T18).

The index is seeded in the per-test app-data folder with synthetic failed files (see
``tests/support/retry_index.py``). The checks read the index rows back, so the command is tested
against the stored state, not against its own output.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import DB_FILE_NAME
from tests.support.retry_index import (
    LOOSE_NAME,
    RETRYABLE_COUNT,
    failure_rows,
    file_rows,
    loose_path,
    retryable_path,
    seed_failures,
)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "Synthetic Folder"


@pytest.fixture
def index_path(isolated_data_dir: Path, folder: Path) -> Path:
    isolated_data_dir.mkdir(parents=True, exist_ok=True)
    path = isolated_data_dir / DB_FILE_NAME
    seed_failures(path, folder)
    return path


def _retryable_names() -> list[str]:
    return [f"synthetic-{number}.pdf" for number in range(1, RETRYABLE_COUNT + 1)]


def _retry_stamps(index_path: Path) -> dict[str, tuple[int, str | None]]:
    """``{file name: (stored size, stored hash)}``: a retried file has size -1 and no hash."""
    return {Path(path).name: (size, digest) for path, _state, size, digest in file_rows(index_path)}


def test_help_shows_the_path_argument_and_the_all_option(runner: CliRunner) -> None:
    result = runner.invoke(app, ["retry", "--help"])

    assert result.exit_code == ExitCode.OK
    assert "PATH" in result.stdout
    assert "--all" in result.stdout


def test_all_queues_every_failed_file_with_an_index_row_and_prints_the_count(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    result = runner.invoke(app, ["retry", "--all"])

    assert result.exit_code == ExitCode.OK
    assert f"Queued {RETRYABLE_COUNT} file(s) for the next indexing run." in result.stdout
    assert "Run: docsearch index" in result.stdout
    assert failure_rows(index_path) == [(str(loose_path(folder)), "locked")]
    assert _retry_stamps(index_path) == {name: (-1, None) for name in _retryable_names()}


def test_json_all_gives_the_count_only(runner: CliRunner, index_path: Path) -> None:
    result = runner.invoke(app, ["--json", "retry", "--all"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout) == {"queued": RETRYABLE_COUNT}
    assert failure_rows(index_path) != []


def test_all_with_nothing_left_queues_zero_and_still_exits_zero(
    runner: CliRunner, index_path: Path
) -> None:
    runner.invoke(app, ["retry", "--all"])

    text = runner.invoke(app, ["retry", "--all"])
    as_json = runner.invoke(app, ["--json", "retry", "--all"])

    assert text.exit_code == ExitCode.OK
    assert "Queued 0 file(s)" in text.stdout
    assert "Run:" not in text.stdout
    assert as_json.exit_code == ExitCode.OK
    assert json.loads(as_json.stdout) == {"queued": 0}


def test_path_queues_only_that_file_and_leaves_the_other_rows(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    target = retryable_path(folder, 1)

    result = runner.invoke(app, ["retry", str(target)])

    assert result.exit_code == ExitCode.OK
    assert "Queued 1 file(s) for the next indexing run." in result.stdout
    assert [path for path, _reason in failure_rows(index_path)] == [
        str(retryable_path(folder, 2)),
        str(retryable_path(folder, 3)),
        str(loose_path(folder)),
    ]
    stamps = _retry_stamps(index_path)
    assert stamps["synthetic-1.pdf"] == (-1, None)
    assert stamps["synthetic-2.pdf"] == (5, "abc")


def test_path_in_a_different_case_is_found(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    other_case = str(retryable_path(folder, 2)).swapcase()

    result = runner.invoke(app, ["--json", "retry", other_case])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout) == {"queued": 1}


def test_json_path_gives_the_count(runner: CliRunner, index_path: Path, folder: Path) -> None:
    result = runner.invoke(app, ["--json", "retry", str(retryable_path(folder, 3))])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout) == {"queued": 1}


def test_an_unknown_path_is_a_usage_error_without_a_traceback(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    unknown = folder / "synthetic-unknown.pdf"

    result = runner.invoke(app, ["retry", str(unknown)])

    assert result.exit_code == ExitCode.USAGE
    assert "not in the problem list" in result.stderr
    assert "Run: docsearch status" in result.stderr
    assert "Traceback" not in result.stderr
    assert result.stdout == ""
    assert len(failure_rows(index_path)) == RETRYABLE_COUNT + 1


def test_a_listed_path_without_an_index_row_is_a_usage_error(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    result = runner.invoke(app, ["retry", str(loose_path(folder))])

    assert result.exit_code == ExitCode.USAGE
    assert "has no index row to retry" in result.stderr
    assert "Traceback" not in result.stderr
    assert len(failure_rows(index_path)) == RETRYABLE_COUNT + 1


def test_both_a_path_and_all_is_a_usage_error(
    runner: CliRunner, index_path: Path, folder: Path
) -> None:
    result = runner.invoke(app, ["retry", str(retryable_path(folder, 1)), "--all"])

    assert result.exit_code == ExitCode.USAGE
    assert "not both" in result.stderr
    assert len(failure_rows(index_path)) == RETRYABLE_COUNT + 1


def test_neither_a_path_nor_all_is_a_usage_error(runner: CliRunner, index_path: Path) -> None:
    result = runner.invoke(app, ["retry"])

    assert result.exit_code == ExitCode.USAGE
    assert "Give a file PATH" in result.stderr
    assert "Traceback" not in result.stderr
    assert len(failure_rows(index_path)) == RETRYABLE_COUNT + 1


def test_output_never_names_another_file(runner: CliRunner, index_path: Path, folder: Path) -> None:
    text = runner.invoke(app, ["retry", str(retryable_path(folder, 1))]).stdout
    everything = runner.invoke(app, ["retry", "--all"]).stdout

    for output in (text, everything):
        assert str(folder) not in output
        assert LOOSE_NAME not in output
        assert all(name not in output for name in _retryable_names())
