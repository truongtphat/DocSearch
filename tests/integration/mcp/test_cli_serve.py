"""``docsearch mcp serve`` as a child process: the CLI entry point of the MCP server (M12-T04).

The child gets its own data folder (DOCSEARCH_DATA_DIR and LOCALAPPDATA), so the developer's
real app data is never touched. Every stdout line must be a JSON-RPC 2.0 message: no banner and
no log line may reach stdout.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

from docsearch.config.loader import write_settings
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.services.agent_access import AgentAccessService
from tests.unit.agent_tools._agent_seed import ROOTS, seed_index
from tests.unit.mcp._mcp_support import EXAMPLE_AGENT, EXAMPLE_VERSION

TIMEOUT_SECONDS: Final = 60
SERVE_ARGS: Final = ["-m", "docsearch", "mcp", "serve"]
REQUESTS: Final[list[dict[str, object]]] = [
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": EXAMPLE_AGENT, "version": EXAMPLE_VERSION},
        },
    },
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "search_documents", "arguments": {"query": "scan"}},
    },
]


def _settings(enabled: bool) -> Settings:
    return Settings(
        roots=ROOTS,
        agents=AgentSettings(enabled=enabled, warning_version=WARNING_VERSION),
    )


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder with a synthetic index, MCP on by default, and Example Agent approved."""
    seed_index(tmp_path)
    write_settings(_settings(enabled=True), tmp_path / "config.toml")
    monkeypatch.setenv("DOCSEARCH_DATA_DIR", str(tmp_path))
    access = AgentAccessService()
    access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
    access.approve(EXAMPLE_AGENT, allow_text=False, accepted_version=WARNING_VERSION)
    return tmp_path


def _run(args: list[str], data_dir: Path) -> tuple[int, str, str]:
    """Run the CLI with the request lines on stdin; return (exit code, stdout, stderr)."""
    payload = b"".join(
        json.dumps(item, ensure_ascii=False).encode("utf-8") + b"\n" for item in REQUESTS
    )
    env = dict(os.environ)
    env["DOCSEARCH_DATA_DIR"] = str(data_dir)
    env["LOCALAPPDATA"] = str(data_dir)
    process = subprocess.Popen(
        [sys.executable, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    stdout, stderr = process.communicate(payload, timeout=TIMEOUT_SECONDS)
    return process.returncode, stdout.decode("utf-8"), stderr.decode("utf-8")


def _replies(stdout: str) -> list[dict[str, object]]:
    """Every stdout line, parsed. Each one must be a JSON-RPC 2.0 message."""
    replies: list[dict[str, object]] = []
    for line in stdout.splitlines():
        message = json.loads(line)
        assert isinstance(message, dict)
        assert message["jsonrpc"] == "2.0"
        replies.append(message)
    return replies


def _call_reply(stdout: str) -> dict[str, object]:
    replies = _replies(stdout)
    assert [reply["id"] for reply in replies] == [1, 2, 3]
    return replies[2]


def test_serve_stdout_holds_only_json_rpc_lines(data_dir: Path) -> None:
    code, stdout, stderr = _run(SERVE_ARGS, data_dir)
    assert code == 0, stderr
    reply = _call_reply(stdout)
    result = reply["result"]
    assert isinstance(result, dict)
    assert result["structuredContent"]["hits"]


def test_serve_config_option_is_read_from_the_given_file(data_dir: Path, tmp_path: Path) -> None:
    write_settings(_settings(enabled=False), data_dir / "config.toml")
    outside = tmp_path / "elsewhere" / "agents.toml"
    write_settings(_settings(enabled=True), outside)
    args = ["-m", "docsearch", "--config", str(outside), "mcp", "serve"]
    code, stdout, stderr = _run(args, data_dir)
    assert code == 0, stderr
    result = _call_reply(stdout)["result"]
    assert isinstance(result, dict)
    assert result["structuredContent"]["hits"]


def test_serve_with_agents_off_in_given_config_is_a_tool_error(
    data_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "agents-off.toml"
    write_settings(_settings(enabled=False), outside)
    args = ["-m", "docsearch", "--config", str(outside), "mcp", "serve"]
    code, stdout, stderr = _run(args, data_dir)
    assert code == 0, stderr
    result = _call_reply(stdout)["result"]
    assert isinstance(result, dict)
    assert result["isError"] is True
    assert "docsearch mcp enable" in json.dumps(result, ensure_ascii=False)


def test_serve_with_a_broken_config_exits_three_and_writes_nothing_to_stdout(
    data_dir: Path, tmp_path: Path
) -> None:
    broken = tmp_path / "broken.toml"
    broken.write_text('[agents]\nenabled = "maybe"\n', encoding="utf-8")
    args = ["-m", "docsearch", "--config", str(broken), "mcp", "serve"]
    code, stdout, stderr = _run(args, data_dir)
    assert code == 3, stderr
    assert stdout == ""
    assert "cannot start" in stderr
