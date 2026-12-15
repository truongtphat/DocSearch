"""Protocol helpers: client info, the _meta block, the reply builders and the tool definitions."""

from __future__ import annotations

from collections.abc import Mapping

from docsearch.agent_tools.base import ToolResult
from docsearch.domain.agent import AgentAccess
from docsearch.mcp.protocol import (
    META_CAPABILITIES,
    META_CLIENT,
    META_VERSION,
    PARSE_ERROR,
    SUPPORTED_VERSIONS,
    ClientInfo,
    client_from,
    error,
    read_meta,
    result,
    tool_definition,
)


class _Tool:
    """A stand-in tool for the definition test; it never runs."""

    name = "zz_tool"
    description = "A tool for tests."

    def input_schema(self) -> Mapping[str, object]:
        return {"type": "object", "properties": {}}

    def available(self, access: AgentAccess) -> bool:
        return access is not AgentAccess.NONE

    def run(self, arguments: Mapping[str, object], access: AgentAccess) -> ToolResult:
        raise AssertionError("not called in this test")


def test_client_from_reads_name_and_version() -> None:
    assert client_from({"name": "Example Agent", "version": "1.0"}) == ClientInfo(
        "Example Agent", "1.0"
    )


def test_client_from_odd_values_gives_no_name() -> None:
    assert client_from(None) == ClientInfo(None, "")
    assert client_from("text") == ClientInfo(None, "")
    assert client_from({"name": 5, "version": None}) == ClientInfo(None, "")


def test_read_meta_needs_version_and_capabilities() -> None:
    assert read_meta({}) is None
    assert read_meta({"_meta": {META_VERSION: "2026-07-28"}}) is None
    assert read_meta({"_meta": {META_VERSION: 1, META_CAPABILITIES: {}}}) is None
    assert read_meta({"_meta": {META_VERSION: "2026-07-28", META_CAPABILITIES: []}}) is None


def test_read_meta_reads_the_client() -> None:
    params = {
        "_meta": {
            META_VERSION: "2026-07-28",
            META_CAPABILITIES: {},
            META_CLIENT: {"name": "local-helper", "version": "0.2"},
        }
    }
    meta = read_meta(params)
    assert meta is not None
    assert meta.version == "2026-07-28"
    assert meta.client == ClientInfo("local-helper", "0.2")


def test_error_and_result_shapes() -> None:
    assert result(7, {"a": 1}) == {"jsonrpc": "2.0", "id": 7, "result": {"a": 1}}
    assert error(None, PARSE_ERROR, "parse error") == {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32700, "message": "parse error"},
    }
    with_data = error(3, -32022, "Unsupported", {"supported": ["x"]})
    assert with_data["error"] == {
        "code": -32022,
        "message": "Unsupported",
        "data": {"supported": ["x"]},
    }


def test_tool_definition_has_read_only_annotations_and_title() -> None:
    definition = tool_definition(_Tool())
    assert definition["name"] == "zz_tool"
    assert definition["title"] == "zz_tool"
    assert definition["inputSchema"] == {"type": "object", "properties": {}}
    assert definition["annotations"] == {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }


def test_supported_versions_list_modern_first() -> None:
    assert SUPPORTED_VERSIONS[0] == "2026-07-28"
    assert "2025-11-25" in SUPPORTED_VERSIONS
