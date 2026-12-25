"""Database errors in access checks and in the message loop never end the server (M12-T03).

A failing call is answered with the fixed text and only the exception class name is logged; the
next call works. A failed ``seen`` is not recorded, so the next request retries it.
"""

from __future__ import annotations

import io
import json
import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from docsearch.mcp.calls import FAILED_MESSAGE
from docsearch.mcp.protocol import INTERNAL_ERROR
from docsearch.mcp.server import serve
from docsearch.mcp.session import McpSession
from tests.unit.agent_tools._agent_seed import seed_index
from tests.unit.mcp._mcp_support import (
    EXAMPLE_AGENT,
    SettingsStore,
    approved_access,
    build_access,
    build_session,
    enabled_settings,
    modern,
    result_of,
    tool_call,
)

LOCKED = "database is locked"


def _fail_once(
    monkeypatch: pytest.MonkeyPatch, target: object, attribute: str, error: Exception
) -> None:
    """Make ``target.attribute`` raise ``error`` on its first call only."""
    original = cast("Callable[..., object]", getattr(target, attribute))
    state = {"failed": False}

    def wrapper(*args: object, **kwargs: object) -> object:
        if not state["failed"]:
            state["failed"] = True
            raise error
        return original(*args, **kwargs)

    monkeypatch.setattr(target, attribute, wrapper)


def _messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records]


def test_decide_failure_is_a_failed_tool_result_and_the_next_call_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db, access = approved_access(tmp_path)
    session = build_session(db, access)
    _fail_once(monkeypatch, access, "decide", sqlite3.OperationalError(LOCKED))
    with caplog.at_level(logging.ERROR, logger="docsearch"):
        first = result_of(session.handle(tool_call("index_status", id=1)))
        second = result_of(session.handle(tool_call("index_status", id=2)))
    assert first["isError"] is True
    assert first["structuredContent"] == {"error": FAILED_MESSAGE}
    messages = _messages(caplog)
    assert "agent tool failed: OperationalError" in messages
    assert not any(LOCKED in message for message in messages)
    assert second["isError"] is False


def test_access_for_failure_lists_the_file_details_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db, access = approved_access(tmp_path)
    session = build_session(db, access)
    _fail_once(monkeypatch, access, "access_for", sqlite3.OperationalError(LOCKED))
    with caplog.at_level(logging.ERROR, logger="docsearch"):
        listed = result_of(session.handle(modern("tools/list")))
    tools = cast("list[dict[str, object]]", listed["tools"])
    assert [tool["name"] for tool in tools] == [
        "search_documents",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]
    messages = _messages(caplog)
    assert "agent access failed: OperationalError" in messages
    assert not any(LOCKED in message for message in messages)


def test_seen_failure_is_logged_not_recorded_and_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    seed_index(tmp_path)
    db = tmp_path / "index.db"
    access = build_access(db, SettingsStore(enabled_settings()))
    session = build_session(db, access)
    _fail_once(monkeypatch, access, "seen", sqlite3.OperationalError(LOCKED))
    with caplog.at_level(logging.ERROR, logger="docsearch"):
        first = result_of(session.handle(modern("tools/list")))
        assert "tools" in first
        assert access.clients() == ()
        session.handle(modern("tools/list", id=2))
    messages = _messages(caplog)
    assert "agent seen failed: OperationalError" in messages
    assert not any(LOCKED in message for message in messages)
    assert [client.name for client in access.clients()] == [EXAMPLE_AGENT]


def _serve_with_first_handle_failing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: bytes
) -> list[dict[str, object]]:
    db, access = approved_access(tmp_path)
    session: McpSession = build_session(db, access)
    _fail_once(monkeypatch, session, "handle", RuntimeError("zqinternal marker"))
    out = io.BytesIO()
    serve(io.BytesIO(payload), out, session)
    return [json.loads(line) for line in out.getvalue().decode("utf-8").splitlines()]


def _ping_line(request_id: int) -> bytes:
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "ping"}).encode() + b"\n"


def test_serve_answers_a_failed_message_with_internal_error_and_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="docsearch"):
        lines = _serve_with_first_handle_failing(
            tmp_path, monkeypatch, _ping_line(1) + _ping_line(2)
        )
    assert len(lines) == 2
    error = cast("dict[str, object]", lines[0]["error"])
    assert lines[0]["id"] == 1
    assert error == {"code": INTERNAL_ERROR, "message": "internal error"}
    assert lines[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}
    messages = _messages(caplog)
    assert "mcp message failed: RuntimeError" in messages
    assert not any("zqinternal marker" in message for message in messages)


def test_serve_gives_no_reply_to_a_failed_notification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notification = b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
    lines = _serve_with_first_handle_failing(tmp_path, monkeypatch, notification + _ping_line(2))
    assert lines == [{"jsonrpc": "2.0", "id": 2, "result": {}}]
