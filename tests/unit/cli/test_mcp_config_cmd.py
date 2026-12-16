"""The output of ``docsearch mcp config`` (M12-T04; the snippets live in services, M12-T05)."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from docsearch.cli.app import app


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
