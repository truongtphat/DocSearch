"""The 2025-11-25 era: initialize, notifications/initialized, ping, requests without _meta."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

import docsearch
from docsearch.mcp.calls import NO_NAME_MESSAGE
from docsearch.mcp.session import INSTRUCTIONS, McpSession
from tests.unit.mcp._mcp_support import approved_session, error_of, result_of


@pytest.fixture
def session(tmp_path: Path) -> McpSession:
    return approved_session(tmp_path)


def _init(
    session: McpSession,
    version: object = "2025-11-25",
    name: str | None = "Example Agent",
    request_id: int = 1,
) -> dict[str, object] | None:
    params: dict[str, object] = {"protocolVersion": version, "capabilities": {}}
    if name is not None:
        params["clientInfo"] = {"name": name, "version": "1.0"}
    return session.handle(
        {"jsonrpc": "2.0", "id": request_id, "method": "initialize", "params": params}
    )


def _plain(
    method: str, request_id: int, params: dict[str, object] | None = None
) -> dict[str, object]:
    """A 2025-11-25 request: no _meta."""
    message: dict[str, object] = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    return message


def test_initialize_echoes_2025_11_25(session: McpSession) -> None:
    body = result_of(_init(session))
    assert body["protocolVersion"] == "2025-11-25"
    assert body["capabilities"] == {"tools": {"listChanged": False}}
    assert body["serverInfo"] == {"name": "DocSearch", "version": docsearch.__version__}
    assert body["instructions"] == INSTRUCTIONS
    assert "resultType" not in body


def test_initialize_echoes_2025_06_18_too(session: McpSession) -> None:
    assert result_of(_init(session, "2025-06-18"))["protocolVersion"] == "2025-06-18"


@pytest.mark.parametrize("requested", ["2024-11-05", "2026-07-28", "1999-01-01", None])
def test_unknown_or_modern_version_gets_the_legacy_offer(
    session: McpSession, requested: object
) -> None:
    assert result_of(_init(session, requested))["protocolVersion"] == "2025-11-25"


def test_initialized_notification_gets_no_reply(session: McpSession) -> None:
    _init(session)
    assert session.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_ping_is_an_empty_result(session: McpSession) -> None:
    assert result_of(session.handle(_plain("ping", 2))) == {}


def test_tools_list_and_call_work_without_meta(session: McpSession) -> None:
    _init(session)
    listed = result_of(session.handle(_plain("tools/list", 2)))
    tools = cast("list[dict[str, object]]", listed["tools"])
    assert [tool["name"] for tool in tools] == [
        "search_documents",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]
    assert "resultType" not in listed

    reply = session.handle(
        _plain("tools/call", 3, {"name": "search_documents", "arguments": {"query": "scan"}})
    )
    body = result_of(reply)
    assert body["isError"] is False
    assert "resultType" not in body
    data = cast("dict[str, object]", body["structuredContent"])
    assert cast("list[object]", data["hits"])


def test_legacy_client_name_comes_from_initialize(session: McpSession) -> None:
    _init(session, name=None)
    reply = session.handle(_plain("tools/call", 2, {"name": "index_status", "arguments": {}}))
    assert result_of(reply)["structuredContent"] == {"error": NO_NAME_MESSAGE}


def test_legacy_session_refuses_meta_free_calls_with_a_plain_error_for_unknown_apps(
    session: McpSession,
) -> None:
    _init(session, name="Other App")
    reply = session.handle(_plain("tools/call", 2, {"name": "index_status", "arguments": {}}))
    body = result_of(reply)
    assert body["isError"] is True
    assert "waiting for approval" in str(
        cast("dict[str, object]", body["structuredContent"])["error"]
    )


def test_bad_legacy_call_params_are_invalid_params(session: McpSession) -> None:
    _init(session)
    reply = session.handle(_plain("tools/call", 2, {"arguments": {}}))
    assert error_of(reply)["code"] == -32602


def test_unknown_legacy_method_is_not_found(session: McpSession) -> None:
    _init(session)
    assert error_of(session.handle(_plain("resources/list", 2)))["code"] == -32601
