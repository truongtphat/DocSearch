"""``docsearch mcp`` commands over an isolated data folder (M12-T04).

Agent apps are seeded with ``AgentAccessService().seen``; the config file is the default one in
the isolated folder unless a test passes ``--config``. Names are fictional.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.common.paths import config_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION, AgentClient, AgentClientState
from docsearch.services.agent_access import AgentAccessService
from tests.unit.cli._support import seed_default_index

AGENT = "Example Agent"
OTHER = "local-helper"
CLOUD_START = "DocSearch works offline"
TEXT_START = "Allow document text?"
CLIENT_KEYS = {
    "name",
    "version",
    "state",
    "text_allowed",
    "first_seen",
    "approved_at",
    "last_used",
}


def _seed(name: str = AGENT, version: str = "1.0") -> None:
    seed_default_index()
    AgentAccessService().seen(name, version)


def _client(name: str = AGENT) -> AgentClient:
    matches = [item for item in AgentAccessService().clients() if item.name == name]
    assert len(matches) == 1
    return matches[0]


def _enable_now() -> None:
    AgentAccessService().enable(WARNING_VERSION)


def test_mcp_help_lists_the_seven_commands(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "--help"])
    assert result.exit_code == 0
    for command in ("serve", "enable", "disable", "clients", "approve", "revoke", "config"):
        assert command in result.stdout


def test_enable_with_yes_turns_access_on(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "enable"], input="yes\n")
    assert result.exit_code == 0, result.output
    assert CLOUD_START in result.stdout
    settings = load_settings()
    assert settings.agents.enabled is True
    assert settings.agents.warning_version == WARNING_VERSION


def test_enable_refuses_without_yes(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "enable"], input="no\n")
    assert result.exit_code == 1
    assert "stays off" in result.stderr
    assert load_settings().agents.enabled is False


def test_enable_refuses_on_empty_input_and_on_end_of_input(runner: CliRunner) -> None:
    empty = runner.invoke(app, ["mcp", "enable"], input="\n")
    assert empty.exit_code == 1
    closed = runner.invoke(app, ["mcp", "enable"], input="")
    assert closed.exit_code == 1
    assert "Aborted" not in closed.stdout
    assert load_settings().agents.enabled is False


def test_enable_accept_warning_skips_the_prompt(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "enable", "--accept-warning"])
    assert result.exit_code == 0, result.output
    assert load_settings().agents.enabled is True


def test_enable_json_keeps_stdout_valid_json(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--json", "mcp", "enable", "--accept-warning"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"enabled": True}
    assert CLOUD_START in result.stderr


def test_disable_turns_access_off_and_keeps_the_accepted_version(runner: CliRunner) -> None:
    _enable_now()
    result = runner.invoke(app, ["mcp", "disable"])
    assert result.exit_code == 0
    assert "AI agent access is off." in result.stdout
    settings = load_settings()
    assert settings.agents.enabled is False
    assert settings.agents.warning_version == WARNING_VERSION


def test_disable_json(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--json", "mcp", "disable"])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"enabled": False}


def test_clients_with_no_agent_app(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "clients"])
    assert result.exit_code == 0
    assert "AI agent access: off" in result.stdout
    assert "No agent app has connected yet." in result.stdout


def test_clients_table_shows_a_seen_app(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "clients"])
    assert result.exit_code == 0
    for header in ("Name", "Version", "State", "Document text", "First seen", "Last used"):
        assert header in result.stdout
    assert AGENT in result.stdout
    assert "pending" in result.stdout


def test_clients_warns_when_the_warning_changed(runner: CliRunner) -> None:
    _seed()
    write_settings(
        Settings(agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION - 1)),
        config_path(),
    )
    result = runner.invoke(app, ["mcp", "clients"])
    assert "The warning changed: run docsearch mcp enable again." in result.stdout


def test_clients_json_shape(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["--json", "mcp", "clients"])
    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert set(data) == {"enabled", "warning_current", "clients"}
    assert data["enabled"] is False
    assert data["warning_current"] is False
    assert len(data["clients"]) == 1
    entry = data["clients"][0]
    assert set(entry) == CLIENT_KEYS
    assert entry["name"] == AGENT
    assert entry["state"] == "pending"
    assert entry["text_allowed"] is False
    assert entry["approved_at"] is None
    assert entry["last_used"] is None
    assert entry["first_seen"].endswith("+00:00")


def test_clients_json_with_no_clients_exits_zero(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--json", "mcp", "clients"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["clients"] == []


def test_approve_with_yes_gives_file_details(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT], input="yes\n")
    assert result.exit_code == 0, result.output
    assert CLOUD_START in result.stdout
    assert f"Approved {AGENT}: file details only." in result.stdout
    client = _client()
    assert client.state is AgentClientState.APPROVED
    assert client.text_allowed is False


def test_approve_refused_changes_nothing(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT], input="no\n")
    assert result.exit_code == 1
    assert "Nothing changed." in result.stderr
    assert _client().state is AgentClientState.PENDING


def test_approve_allow_text_asks_a_second_question_and_refusal_blocks_it(
    runner: CliRunner,
) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT, "--allow-text"], input="yes\nno\n")
    assert result.exit_code == 1
    assert TEXT_START in result.stdout
    client = _client()
    assert client.state is AgentClientState.PENDING
    assert client.text_allowed is False


def test_approve_allow_text_with_two_yes_answers_allows_text(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT, "--allow-text"], input="yes\nyes\n")
    assert result.exit_code == 0, result.output
    assert f"Approved {AGENT}: file details and document text." in result.stdout
    client = _client()
    assert client.state is AgentClientState.APPROVED
    assert client.text_allowed is True


def test_approve_accept_warning_with_text_asks_nothing(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT, "--accept-warning", "--allow-text"])
    assert result.exit_code == 0, result.output
    assert _client().text_allowed is True


def test_approve_json_prints_the_client(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["--json", "mcp", "approve", AGENT, "--accept-warning"])
    assert result.exit_code == 0, result.output
    entry = json.loads(result.stdout)
    assert set(entry) == CLIENT_KEYS
    assert entry["state"] == "approved"


def test_approve_unknown_name_exits_one(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "approve", "Nobody Here", "--accept-warning"])
    assert result.exit_code == 1
    assert "no agent app with that name" in result.stderr


def test_approve_while_off_says_so(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["mcp", "approve", AGENT, "--accept-warning"])
    assert result.exit_code == 0
    assert "AI agent access is still off: run docsearch mcp enable." in result.stdout


def test_revoke_clears_text_access(runner: CliRunner) -> None:
    _seed()
    AgentAccessService().approve(AGENT, allow_text=True, accepted_version=WARNING_VERSION)
    result = runner.invoke(app, ["mcp", "revoke", AGENT])
    assert result.exit_code == 0
    assert f"Revoked {AGENT}." in result.stdout
    client = _client()
    assert client.state is AgentClientState.REVOKED
    assert client.text_allowed is False


def test_revoke_json_prints_the_client(runner: CliRunner) -> None:
    _seed()
    result = runner.invoke(app, ["--json", "mcp", "revoke", AGENT])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["state"] == "revoked"


def test_revoke_unknown_name_exits_one(runner: CliRunner) -> None:
    result = runner.invoke(app, ["mcp", "revoke", OTHER])
    assert result.exit_code == 1
    assert "no agent app with that name" in result.stderr


def test_config_option_is_honoured_by_enable(runner: CliRunner, tmp_path: Path) -> None:
    custom = tmp_path / "elsewhere" / "custom.toml"
    result = runner.invoke(app, ["--config", str(custom), "mcp", "enable", "--accept-warning"])
    assert result.exit_code == 0, result.output
    assert load_settings(custom).agents.enabled is True
    assert not config_path().exists()


def test_broken_config_exits_three(runner: CliRunner, tmp_path: Path) -> None:
    broken = tmp_path / "broken.toml"
    broken.write_text("workers = [\n", encoding="utf-8")
    result = runner.invoke(app, ["--config", str(broken), "mcp", "clients"])
    assert result.exit_code == 3
    assert "error:" in result.stderr
