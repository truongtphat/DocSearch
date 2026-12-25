"""The 2026-07-28 era: server/discover, _meta checks, tools with _meta, and malformed messages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from docsearch.agent_tools.base import ToolRegistry, ToolResult
from docsearch.domain.agent import AgentAccess
from docsearch.mcp.calls import NO_NAME_MESSAGE
from docsearch.mcp.framing import MAX_MESSAGE_BYTES
from docsearch.mcp.protocol import (
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    SUPPORTED_VERSIONS,
    UNSUPPORTED_VERSION,
)
from docsearch.mcp.session import TOO_LARGE_MESSAGE, McpSession
from tests.unit.mcp._mcp_support import (
    approved_access,
    approved_session,
    error_of,
    modern,
    result_of,
    tool_call,
)


@pytest.fixture
def session(tmp_path: Path) -> McpSession:
    return approved_session(tmp_path)


def _names(reply: dict[str, object] | None) -> list[str]:
    tools = cast("list[dict[str, object]]", result_of(reply)["tools"])
    return [str(tool["name"]) for tool in tools]


def test_server_discover_lists_both_eras_and_server_info(session: McpSession) -> None:
    reply = session.handle(modern("server/discover", client=None))
    body = result_of(reply)
    assert body["resultType"] == "complete"
    assert body["supportedVersions"] == list(SUPPORTED_VERSIONS)
    assert body["capabilities"] == {"tools": {"listChanged": False}}
    assert body["cacheScope"] == "public"
    meta = cast("dict[str, object]", body["_meta"])
    server = cast("dict[str, object]", meta["io.modelcontextprotocol/serverInfo"])
    assert server["name"] == "DocSearch"


def test_tools_list_hides_read_page_without_text_access(session: McpSession) -> None:
    reply = session.handle(modern("tools/list"))
    assert _names(reply) == [
        "search_documents",
        "index_status",
        "get_invoices",
        "get_contracts",
    ]
    body = result_of(reply)
    assert body["resultType"] == "complete"
    assert body["ttlMs"] == 10_000
    assert body["cacheScope"] == "private"
    assert "_meta" in body


def test_tools_call_search_with_meta_returns_hits(session: McpSession) -> None:
    reply = session.handle(tool_call("search_documents", {"query": "scan"}))
    body = result_of(reply)
    assert body["isError"] is False
    assert body["resultType"] == "complete"
    data = cast("dict[str, object]", body["structuredContent"])
    hits = cast("list[dict[str, object]]", data["hits"])
    assert [hit["file_name"] for hit in hits] == ["scan_hop_dong.pdf"]
    content = cast("list[dict[str, object]]", body["content"])
    assert json.loads(str(content[0]["text"])) == data


def test_missing_meta_is_invalid_params(session: McpSession) -> None:
    reply = session.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    error = error_of(reply)
    assert error["code"] == INVALID_PARAMS
    assert error["message"] == "missing protocol version or client capabilities in _meta"
    assert reply is not None and reply["id"] == 3


def test_old_version_in_meta_is_unsupported_with_the_list(tmp_path: Path) -> None:
    session = approved_session(tmp_path)
    reply = session.handle(modern("tools/list", version="2025-11-25"))
    error = error_of(reply)
    assert error["code"] == UNSUPPORTED_VERSION
    assert error["data"] == {"supported": list(SUPPORTED_VERSIONS), "requested": "2025-11-25"}


def test_unknown_method_is_not_found_and_does_not_echo_the_method(session: McpSession) -> None:
    reply = session.handle(modern("zqsecretmethod"))
    error = error_of(reply)
    assert error["code"] == METHOD_NOT_FOUND
    assert error["message"] == "method not found"
    assert "zqsecretmethod" not in json.dumps(reply)


def test_notifications_never_get_a_reply(session: McpSession) -> None:
    assert session.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert session.handle({"jsonrpc": "2.0", "method": "notifications/cancelled"}) is None
    assert session.handle({"jsonrpc": "2.0", "method": "notifications/zq"}) is None


def test_batch_array_is_invalid_request(session: McpSession) -> None:
    reply = session.handle([modern("ping")])
    assert error_of(reply)["code"] == INVALID_REQUEST
    assert reply is not None and reply["id"] is None


def test_bool_id_is_rejected(session: McpSession) -> None:
    reply = session.handle({"jsonrpc": "2.0", "id": True, "method": "ping"})
    assert error_of(reply)["code"] == INVALID_REQUEST
    assert reply is not None and reply["id"] is None


def test_wrong_jsonrpc_or_non_object_is_invalid_request(session: McpSession) -> None:
    bad_version = {"jsonrpc": "1.0", "id": 4, "method": "ping"}
    reply = session.handle(bad_version)
    assert error_of(reply)["code"] == INVALID_REQUEST
    assert reply is not None and reply["id"] == 4
    assert error_of(session.handle("text"))["code"] == INVALID_REQUEST


def test_tools_call_needs_a_name_and_an_arguments_object(session: McpSession) -> None:
    no_name = session.handle(modern("tools/call", {"arguments": {}}))
    assert error_of(no_name)["code"] == INVALID_PARAMS
    bad_args = session.handle(modern("tools/call", {"name": "index_status", "arguments": [1]}))
    assert error_of(bad_args)["code"] == INVALID_PARAMS


def test_ping_is_answered_with_an_empty_result(session: McpSession) -> None:
    assert result_of(session.handle(modern("ping"))) == {}


def test_result_too_large_becomes_a_tool_error(tmp_path: Path) -> None:
    class BigTool:
        name = "big_tool"
        description = "Returns too much data."

        def input_schema(self) -> dict[str, object]:
            return {"type": "object", "properties": {}}

        def available(self, access: AgentAccess) -> bool:
            return True

        def run(self, arguments: object, access: AgentAccess) -> ToolResult:
            return ToolResult(data={"text": "x" * (MAX_MESSAGE_BYTES + 10)}, count=1)

    _db, access = approved_access(tmp_path)
    session = McpSession(ToolRegistry([BigTool()]), access)
    reply = session.handle(tool_call("big_tool"))
    body = result_of(reply)
    assert body["isError"] is True
    assert body["structuredContent"] == {"error": TOO_LARGE_MESSAGE}


def test_client_without_name_is_refused_as_a_tool_error(session: McpSession) -> None:
    reply = session.handle(tool_call("index_status", client=None))
    body = result_of(reply)
    assert body["isError"] is True
    assert body["structuredContent"] == {"error": NO_NAME_MESSAGE}
