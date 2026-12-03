"""``docsearch survey`` through the real root app, on a tiny generated tree (M1-T08)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands import survey_cmd
from docsearch.cli.output import ExitCode
from docsearch.common.paths import CONFIG_FILE_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch_testkit.pdf_gen import generate_set_a

DOC_COUNT = 2


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    """A folder with two generated text PDFs (two files, a few pages each)."""
    folder = tmp_path / "docs"
    generate_set_a(folder, count=DOC_COUNT)
    return folder


def _summary_value(stdout: str, measure: str) -> str:
    for line in stdout.splitlines():
        if line.startswith(measure):
            return line[len(measure) :].strip()
    raise AssertionError(f"row not found: {measure}")


def test_survey_table_output(runner: CliRunner, docs: Path) -> None:
    result = runner.invoke(app, ["survey", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert _summary_value(result.stdout, "Files seen") == str(DOC_COUNT)
    assert _summary_value(result.stdout, "Files readable") == str(DOC_COUNT)
    assert "OCR estimate (hours)" in result.stdout
    assert "No problems found." in result.stdout
    assert str(docs) not in result.stdout
    assert result.stderr == ""


def test_survey_json_valid(runner: CliRunner, docs: Path) -> None:
    result = runner.invoke(app, ["--json", "survey", str(docs)])

    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert payload["files_seen"] == DOC_COUNT
    assert payload["files_by_kind"] == {"pdf": DOC_COUNT}
    assert payload["roots"] == [docs.as_posix()]
    assert payload["pdf_pages"] > 0


def test_survey_aggregate_only_json_has_no_paths(runner: CliRunner, docs: Path) -> None:
    result = runner.invoke(app, ["--json", "survey", "--aggregate-only", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert str(docs) not in result.stdout
    payload = json.loads(result.stdout)
    assert "roots" not in payload
    assert all("path" not in item for item in payload["largest_files"])


def test_survey_out_md_and_json(runner: CliRunner, docs: Path, tmp_path: Path) -> None:
    md_target = tmp_path / "reports" / "nested" / "survey.md"
    json_target = tmp_path / "reports" / "survey.json"

    md_result = runner.invoke(
        app, ["survey", "--aggregate-only", "--out", str(md_target), str(docs)]
    )
    json_result = runner.invoke(
        app, ["survey", "--aggregate-only", "--out", str(json_target), str(docs)]
    )

    assert md_result.exit_code == ExitCode.OK
    assert json_result.exit_code == ExitCode.OK
    md_text = md_target.read_text(encoding="utf-8")
    assert md_text.startswith("# DocSearch survey report")
    assert "## Pages" in md_text
    assert str(docs) not in md_text
    payload = json.loads(json_target.read_text(encoding="utf-8"))
    assert payload["files_seen"] == DOC_COUNT
    assert "roots" not in payload


def test_survey_bad_out_extension_exit_2(runner: CliRunner, docs: Path, tmp_path: Path) -> None:
    target = tmp_path / "survey.txt"

    result = runner.invoke(app, ["survey", "--out", str(target), str(docs)])

    assert result.exit_code == ExitCode.USAGE
    assert "--out must end in .md or .json" in result.stderr
    assert not target.exists()


def test_no_roots_exit_2(runner: CliRunner) -> None:
    result = runner.invoke(app, ["survey"])

    assert result.exit_code == ExitCode.USAGE
    assert "no roots" in result.stderr
    assert result.stdout == ""


def test_configured_roots_are_used_when_no_argument(
    runner: CliRunner, docs: Path, isolated_data_dir: Path
) -> None:
    write_settings(Settings(roots=(docs,)), isolated_data_dir / CONFIG_FILE_NAME)

    result = runner.invoke(app, ["--json", "survey"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout)["files_seen"] == DOC_COUNT


def test_all_roots_offline_exit_4(runner: CliRunner, tmp_path: Path) -> None:
    missing = tmp_path / "missing_drive"

    result = runner.invoke(app, ["survey", str(missing)])

    assert result.exit_code == ExitCode.OFFLINE
    assert "warning: source folder offline" in result.stderr
    assert missing.as_posix() in result.stderr


def test_offline_warning_hides_path_with_aggregate_only(runner: CliRunner, tmp_path: Path) -> None:
    missing = tmp_path / "missing_drive"

    result = runner.invoke(app, ["survey", "--aggregate-only", str(missing)])

    assert result.exit_code == ExitCode.OFFLINE
    assert "(path hidden)" in result.stderr
    assert str(missing) not in result.stderr


def test_some_roots_offline_exit_0(runner: CliRunner, docs: Path, tmp_path: Path) -> None:
    result = runner.invoke(app, ["--json", "survey", str(docs), str(tmp_path / "missing")])

    assert result.exit_code == ExitCode.OK
    assert "source folder offline" in result.stderr
    assert json.loads(result.stdout)["offline_root_count"] == 1


def test_progress_not_in_stdout_with_json(
    runner: CliRunner, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(survey_cmd, "_stderr_is_tty", lambda: True)

    result = runner.invoke(app, ["--json", "survey", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert "\r" not in result.stdout
    assert json.loads(result.stdout)["files_seen"] == DOC_COUNT
    assert "files seen" not in result.stderr


def test_progress_rewrites_stderr_line_on_terminal(
    runner: CliRunner, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(survey_cmd, "_stderr_is_tty", lambda: True)

    result = runner.invoke(app, ["survey", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert f"\rfiles seen: {DOC_COUNT}" in result.stderr
    assert "\r" not in result.stdout


def test_no_progress_when_stderr_is_not_a_terminal(runner: CliRunner, docs: Path) -> None:
    result = runner.invoke(app, ["survey", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert "files seen" not in result.stderr
