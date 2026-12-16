"""The launch command and setup snippets of ``docsearch mcp config`` (M12-T04).

Pure functions get temp folders and a fake executable; the command tests use CliRunner.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.cli.commands.mcp_config import (
    LaunchCommand,
    code_snippet,
    desktop_snippet,
    generic_snippet,
    launch_command,
)

SERVER = ("mcp", "serve")


def _script_name() -> str:
    return "docsearch.exe" if os.name == "nt" else "docsearch"


def test_frozen_build_runs_the_installed_cli(tmp_path: Path) -> None:
    exe = tmp_path / "docsearch-cli.exe"
    cmd = launch_command(frozen=True, executable=exe, scripts_dir=tmp_path)
    assert cmd == LaunchCommand(str(exe), SERVER)


def test_venv_script_is_used_when_it_exists(tmp_path: Path) -> None:
    (tmp_path / _script_name()).write_text("", encoding="utf-8")
    exe = tmp_path / "python.exe"
    cmd = launch_command(frozen=False, executable=exe, scripts_dir=tmp_path)
    assert cmd == LaunchCommand(str(tmp_path / _script_name()), SERVER)


def test_python_module_is_the_fallback(tmp_path: Path) -> None:
    exe = tmp_path / "python.exe"
    cmd = launch_command(frozen=False, executable=exe, scripts_dir=tmp_path)
    assert cmd == LaunchCommand(str(exe), ("-m", "docsearch", "mcp", "serve"))


def test_config_goes_before_the_subcommand(tmp_path: Path) -> None:
    config = tmp_path / "my config.toml"
    exe = tmp_path / "python.exe"
    cmd = launch_command(frozen=False, executable=exe, scripts_dir=tmp_path, config=config)
    assert cmd.args == ("-m", "docsearch", "--config", str(config), "mcp", "serve")


def test_desktop_and_generic_snippets_parse_as_json() -> None:
    cmd = LaunchCommand("D:/Tools/docsearch.exe", SERVER)
    desktop = json.loads(desktop_snippet(cmd))
    assert desktop == {
        "mcpServers": {"docsearch": {"command": "D:/Tools/docsearch.exe", "args": ["mcp", "serve"]}}
    }
    generic = json.loads(generic_snippet(cmd))
    assert generic == {
        "command": "D:/Tools/docsearch.exe",
        "args": ["mcp", "serve"],
        "transport": "stdio",
    }


def test_code_snippet_quotes_a_path_with_a_space() -> None:
    cmd = LaunchCommand("D:/Tools Folder/docsearch.exe", SERVER)
    line = code_snippet(cmd)
    assert line == 'claude mcp add docsearch -- "D:/Tools Folder/docsearch.exe" mcp serve'


def test_code_snippet_quotes_the_command_even_without_spaces() -> None:
    cmd = LaunchCommand("D:/Tools/docsearch.exe", SERVER)
    assert code_snippet(cmd) == 'claude mcp add docsearch -- "D:/Tools/docsearch.exe" mcp serve'


def test_mcp_config_json_has_the_documented_keys(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--json", "mcp", "config"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert set(data) == {"command", "args", "claude_desktop", "claude_code"}
    assert data["args"][-2:] == ["mcp", "serve"]
    assert data["claude_desktop"]["mcpServers"]["docsearch"]["command"] == data["command"]
    assert isinstance(data["claude_code"], str)


def test_mcp_config_text_has_three_sections_and_the_last_line(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "config"])
    assert result.exit_code == 0
    assert "Claude Desktop (claude_desktop_config.json):" in result.stdout
    assert "Claude Code (run in a terminal):" in result.stdout
    assert "Other MCP clients:" in result.stdout
    assert result.stdout.rstrip().splitlines()[-1] == (
        "Then approve the app: docsearch mcp clients, docsearch mcp approve <name>."
    )


def test_mcp_config_client_desktop_prints_only_that_section(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "config", "--client", "desktop"])
    assert result.exit_code == 0
    assert "Claude Desktop (claude_desktop_config.json):" in result.stdout
    assert "Claude Code" not in result.stdout
    assert "Other MCP clients" not in result.stdout


def test_mcp_config_unknown_client_is_a_usage_error(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "config", "--client", "nope"])
    assert result.exit_code == 2
