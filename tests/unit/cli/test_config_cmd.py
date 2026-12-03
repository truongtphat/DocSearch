"""``docsearch config init`` and ``docsearch config show`` through the real root app."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import CONFIG_FILE_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings


def _default_config(isolated_data_dir: Path) -> Path:
    return isolated_data_dir / CONFIG_FILE_NAME


def _table_values(stdout: str) -> dict[str, str]:
    """Parse the ``key  value`` table printed by ``config show`` (header and rule skipped)."""
    values: dict[str, str] = {}
    for line in stdout.splitlines()[2:]:
        key, _, value = line.partition("  ")
        values[key.strip()] = value.strip()
    return values


def test_config_init_creates_file_and_refuses_overwrite(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    target = _default_config(isolated_data_dir)
    first = runner.invoke(app, ["config", "init"])
    assert first.exit_code == ExitCode.OK
    assert target.is_file()

    second = runner.invoke(app, ["config", "init"])
    assert second.exit_code == ExitCode.USAGE
    assert str(target) in second.stderr
    assert "--force" in second.stderr


def test_config_init_force_overwrites(
    runner: CliRunner, isolated_data_dir: Path, tmp_path: Path
) -> None:
    target = tmp_path / "custom.toml"
    target.write_text("# old content\n", encoding="utf-8")

    refused = runner.invoke(app, ["--config", str(target), "config", "init"])
    assert refused.exit_code == ExitCode.USAGE
    assert target.read_text(encoding="utf-8") == "# old content\n"

    forced = runner.invoke(app, ["--config", str(target), "config", "init", "--force"])
    assert forced.exit_code == ExitCode.OK
    assert "workers = 2" in target.read_text(encoding="utf-8")


def test_config_init_json_stdout_is_only_json(runner: CliRunner, isolated_data_dir: Path) -> None:
    result = runner.invoke(app, ["--json", "config", "init"])
    assert result.exit_code == ExitCode.OK
    payload = json.loads(result.stdout)
    assert payload["written"] is True
    assert result.stderr == ""


def test_config_show_defaults_table(runner: CliRunner, isolated_data_dir: Path) -> None:
    result = runner.invoke(app, ["config", "show"])
    assert result.exit_code == ExitCode.OK
    values = _table_values(result.stdout)
    assert values["workers"] == "2"
    assert values["ocr_mode"] == "index-only"
    assert values["ui_language"] == "vi"
    assert values["classify.min_text_chars"] == "25"
    assert values["data_dir"] == "(not set)"


def test_config_show_json_is_valid_json_and_unicode(
    runner: CliRunner, isolated_data_dir: Path
) -> None:
    target = _default_config(isolated_data_dir)
    write_settings(Settings(roots=(Path("D:/Tài liệu"),)), target)

    result = runner.invoke(app, ["--json", "config", "show"])
    assert result.exit_code == ExitCode.OK
    assert "Tài liệu" in result.stdout
    assert "\\u" not in result.stdout
    payload = json.loads(result.stdout)
    assert payload["roots"] == ["D:/Tài liệu"]
    assert payload["classify"]["min_text_chars"] == 25


def test_config_show_uses_config_option(runner: CliRunner, tmp_path: Path) -> None:
    custom = tmp_path / "custom.toml"
    write_settings(Settings(workers=5), custom)
    result = runner.invoke(app, ["--config", str(custom), "--json", "config", "show"])
    assert result.exit_code == ExitCode.OK
    assert json.loads(result.stdout)["workers"] == 5


def test_bad_config_exits_3_with_key_name(runner: CliRunner, isolated_data_dir: Path) -> None:
    target = _default_config(isolated_data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("workers = 0\n", encoding="utf-8")

    result = runner.invoke(app, ["config", "show"])
    assert result.exit_code == ExitCode.CONFIG
    assert "workers" in result.stderr
    assert result.stdout == ""
