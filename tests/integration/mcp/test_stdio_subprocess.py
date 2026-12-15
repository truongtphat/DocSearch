"""The server as a child process over stdin and stdout (M12-T03).

The child gets its own data folder (DOCSEARCH_DATA_DIR and LOCALAPPDATA), so the developer's
real app data is never touched. Every stdout line must be a JSON-RPC message. A Python audit
hook that fails on any socket event proves that a whole session creates no socket.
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
from tests.unit.mcp._mcp_support import EXAMPLE_AGENT, EXAMPLE_VERSION, tool_call

TIMEOUT_SECONDS: Final = 60
MODULE_ARGS: Final = ["-m", "docsearch.mcp"]
AUDIT_DRIVER: Final = (
    "import sys\n"
    "def _no_sockets(event, args):\n"
    "    if event.startswith('socket.'):\n"
    "        raise RuntimeError('socket use is forbidden')\n"
    "sys.addaudithook(_no_sockets)\n"
    "from docsearch.mcp.server import main\n"
    "raise SystemExit(main())\n"
)
PROBE_DRIVER: Final = (
    "import sys\n"
    "def _no_sockets(event, args):\n"
    "    if event.startswith('socket.'):\n"
    "        raise RuntimeError('socket use is forbidden')\n"
    "sys.addaudithook(_no_sockets)\n"
    "import socket\n"
    "socket.socket()\n"
)
LEGACY_REQUESTS: Final[list[dict[str, object]]] = [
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


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder with a synthetic index, MCP on, and Example Agent approved."""
    seed_index(tmp_path)
    settings = Settings(
        roots=ROOTS, agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION)
    )
    write_settings(settings, tmp_path / "config.toml")
    monkeypatch.setenv("DOCSEARCH_DATA_DIR", str(tmp_path))
    access = AgentAccessService()
    access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
    access.approve(EXAMPLE_AGENT, allow_text=False, accepted_version=WARNING_VERSION)
    return tmp_path


def _encode(requests: list[dict[str, object]]) -> bytes:
    return b"".join(
        json.dumps(item, ensure_ascii=False).encode("utf-8") + b"\n" for item in requests
    )


def _run(args: list[str], requests: list[dict[str, object]], data_dir: Path) -> tuple[int, str]:
    return _run_bytes(args, _encode(requests), data_dir)


def _run_bytes(args: list[str], payload: bytes, data_dir: Path) -> tuple[int, str]:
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
    return process.returncode, stdout.decode("utf-8") + "\n--stderr--\n" + stderr.decode("utf-8")


def _replies(output: str) -> list[dict[str, object]]:
    """Every stdout line, parsed; each must be a JSON-RPC 2.0 message."""
    replies: list[dict[str, object]] = []
    for line in output.split("\n--stderr--\n", 1)[0].splitlines():
        message = json.loads(line)
        assert message["jsonrpc"] == "2.0"
        replies.append(message)
    return replies


def _hits(reply: dict[str, object]) -> list[object]:
    body = reply["result"]
    assert isinstance(body, dict)
    data = body["structuredContent"]
    assert isinstance(data, dict)
    hits = data["hits"]
    assert isinstance(hits, list)
    return hits


def test_legacy_session_initialize_list_and_call(data_dir: Path) -> None:
    code, output = _run(MODULE_ARGS, LEGACY_REQUESTS, data_dir)
    assert code == 0, output
    replies = _replies(output)
    assert [reply["id"] for reply in replies] == [1, 2, 3]
    assert _hits(replies[2])


def test_modern_session_discover_then_call(data_dir: Path) -> None:
    requests: list[dict[str, object]] = [
        {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {}},
        tool_call("search_documents", {"query": "scan"}, id=2),
    ]
    code, output = _run(MODULE_ARGS, requests, data_dir)
    assert code == 0, output
    replies = _replies(output)
    assert [reply["id"] for reply in replies] == [1, 2]
    assert _hits(replies[1])


def test_session_creates_no_socket(data_dir: Path) -> None:
    code, output = _run(["-c", AUDIT_DRIVER], LEGACY_REQUESTS, data_dir)
    assert code == 0, output
    replies = _replies(output)
    assert [reply["id"] for reply in replies] == [1, 2, 3]
    assert _hits(replies[2])


def test_audit_hook_is_live_so_the_no_socket_test_means_something(data_dir: Path) -> None:
    code, output = _run(["-c", PROBE_DRIVER], [], data_dir)
    assert code != 0
    assert "socket use is forbidden" in output


def test_malformed_and_oversize_lines_get_error_replies_and_the_session_goes_on(
    data_dir: Path,
) -> None:
    oversize = b"x" * (1_048_576 + 10) + b"\n"
    payload = b"{not json\n" + oversize + _encode([{"jsonrpc": "2.0", "id": 3, "method": "ping"}])
    code, output = _run_bytes(MODULE_ARGS, payload, data_dir)
    assert code == 0, output
    replies = _replies(output)
    assert [reply["id"] for reply in replies] == [None, None, 3]
    first = replies[0]["error"]
    second = replies[1]["error"]
    assert isinstance(first, dict) and first["code"] == -32700
    assert isinstance(second, dict) and second["code"] == -32600
    assert replies[2]["result"] == {}
