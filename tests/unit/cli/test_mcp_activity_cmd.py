"""``docsearch mcp clients --activity`` shows the same calls, in the same order, as the app.

The data folder is isolated by the CLI fixtures; the app names are fictional.
"""

from __future__ import annotations

import json

from typer.testing import CliRunner

from docsearch.cli.app import app
from docsearch.services.agent_access import AgentAccessService
from tests.unit.cli._support import seed_default_index

AGENT = "Example Agent"
OTHER = "local-helper"
ACTIVITY_KEYS = {"at", "client", "tool", "allowed"}


def _seed_calls() -> None:
    seed_default_index()
    service = AgentAccessService()
    service.record_call(AGENT, "search_documents", True)
    service.record_call(OTHER, "read_page", False)


def test_activity_text_lists_the_newest_call_first(runner: CliRunner) -> None:
    _seed_calls()
    result = runner.invoke(app, ["mcp", "clients", "--activity"])
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    other_line = next(i for i, line in enumerate(lines) if OTHER in line)
    agent_line = next(i for i, line in enumerate(lines) if AGENT in line)
    assert other_line < agent_line
    assert "blocked" in lines[other_line]
    assert "allowed" in lines[agent_line]


def test_activity_json_matches_the_app_order_and_keys(runner: CliRunner) -> None:
    _seed_calls()
    result = runner.invoke(app, ["--json", "mcp", "clients", "--activity"])
    assert result.exit_code == 0

    payload = json.loads(result.stdout)
    rows = payload["activity"]
    assert all(set(row) == ACTIVITY_KEYS for row in rows)
    app_calls = AgentAccessService().recent_calls()
    app_order = [(call.client, call.tool, call.allowed) for call in app_calls]
    cli_order = [(row["client"], row["tool"], row["allowed"]) for row in rows]
    assert (
        cli_order == app_order == [(OTHER, "read_page", False), (AGENT, "search_documents", True)]
    )


def test_activity_with_no_calls_says_so(runner: CliRunner) -> None:
    seed_default_index()
    result = runner.invoke(app, ["mcp", "clients", "--activity"])
    assert result.exit_code == 0
    assert "No tool call has been recorded yet." in result.stdout
