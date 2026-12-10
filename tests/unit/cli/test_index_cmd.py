"""``docsearch index`` through the root app on generated folders (M2-T11)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import CONFIG_FILE_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.index.control import HEARTBEAT_KEY, write_control
from docsearch.services.indexing import open_default_index
from docsearch_testkit.pdf_gen import generate_set_a

DOC_COUNT = 2


def _value(stdout: str, measure: str) -> str:
    for line in stdout.splitlines():
        if line.startswith(measure):
            return line[len(measure) :].strip()
    raise AssertionError(f"row not found: {measure}")


def _docs(tmp_path: Path) -> Path:
    folder = tmp_path / "docs"
    generate_set_a(folder, count=DOC_COUNT)
    return folder


def test_index_help_names_the_roots(runner: CliRunner) -> None:
    result = runner.invoke(app, ["index", "--help"])

    assert result.exit_code == ExitCode.OK
    assert "Folders to index" in result.stdout


def test_index_without_roots_is_a_usage_error(runner: CliRunner) -> None:
    result = runner.invoke(app, ["index"])

    assert result.exit_code == ExitCode.USAGE
    assert "no roots" in result.stderr


def test_index_prints_the_run_summary(runner: CliRunner, tmp_path: Path) -> None:
    docs = _docs(tmp_path)

    result = runner.invoke(app, ["index", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert _value(result.stdout, "New") == str(DOC_COUNT)
    for measure in ("Changed", "Touched", "Deleted", "Moved", "Failed"):
        assert _value(result.stdout, measure) == "0"
    assert "indexing ..." in result.stderr
    assert "index run took" in result.stderr


def test_second_run_finds_nothing_new(runner: CliRunner, tmp_path: Path) -> None:
    docs = _docs(tmp_path)
    runner.invoke(app, ["index", str(docs)])

    result = runner.invoke(app, ["index", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert _value(result.stdout, "New") == "0"
    assert _value(result.stdout, "Touched") == "0"


def test_json_summary_has_counts_and_no_paths(runner: CliRunner, tmp_path: Path) -> None:
    docs = _docs(tmp_path)

    result = runner.invoke(app, ["--json", "index", str(docs)])

    assert result.exit_code == ExitCode.OK
    assert result.stderr == ""
    payload = json.loads(result.stdout)
    assert payload["kind"] == "manual"
    assert payload["new"] == DOC_COUNT
    assert payload["failed"] == 0
    assert str(docs) not in result.stdout


def test_configured_roots_are_used_without_arguments(
    runner: CliRunner, tmp_path: Path, isolated_data_dir: Path
) -> None:
    docs = _docs(tmp_path)
    write_settings(Settings(roots=(docs,)), isolated_data_dir / CONFIG_FILE_NAME)

    result = runner.invoke(app, ["--json", "index"])

    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout)["new"] == DOC_COUNT


def test_argument_roots_win_over_configured_roots(
    runner: CliRunner, tmp_path: Path, isolated_data_dir: Path
) -> None:
    configured = tmp_path / "configured"
    generate_set_a(configured, count=1)
    chosen = _docs(tmp_path)
    write_settings(Settings(roots=(configured,)), isolated_data_dir / CONFIG_FILE_NAME)

    result = runner.invoke(app, ["--json", "index", str(chosen)])

    assert json.loads(result.stdout)["new"] == DOC_COUNT


def test_broken_config_exits_with_config_code(runner: CliRunner, tmp_path: Path) -> None:
    bad = tmp_path / "config.toml"
    bad.write_text("this is = = not toml [", encoding="utf-8")

    result = runner.invoke(app, ["--config", str(bad), "index", str(tmp_path)])

    assert result.exit_code == ExitCode.CONFIG


def test_index_writes_the_index_into_the_data_dir(
    runner: CliRunner, tmp_path: Path, isolated_data_dir: Path
) -> None:
    docs = _docs(tmp_path)

    runner.invoke(app, ["index", str(docs)])

    assert (isolated_data_dir / "index.db").is_file()


def test_index_refuses_while_the_apps_indexer_runs(
    runner: CliRunner, tmp_path: Path, isolated_data_dir: Path
) -> None:
    # M10-T08: two indexers saving the same new file stopped the CLI run on a second PC.
    docs = _docs(tmp_path)
    conn = open_default_index()
    try:
        write_control(conn, HEARTBEAT_KEY, datetime.now(UTC).isoformat())
        conn.commit()
    finally:
        conn.close()

    result = runner.invoke(app, ["index", str(docs)])

    assert result.exit_code == ExitCode.FAILURE
    assert "the DocSearch app is indexing now" in result.stderr
    assert "Update now" in result.stderr
