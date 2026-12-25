"""MCP protocol constants, JSON-RPC message builders and the tool definitions (M12-T03, D-088).

Plain functions over JSON-ready dicts. Error texts are fixed English texts: they never contain a
method name, an argument or document text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from docsearch import __version__
from docsearch.agent_tools.base import Tool

MODERN_VERSION: Final = "2026-07-28"
LEGACY_VERSIONS: Final = (
    "2025-11-25",
    "2025-06-18",
)  # first = offered to an unknown legacy request
SUPPORTED_VERSIONS: Final = (MODERN_VERSION, *LEGACY_VERSIONS)
META_VERSION: Final = "io.modelcontextprotocol/protocolVersion"
META_CAPABILITIES: Final = "io.modelcontextprotocol/clientCapabilities"
META_CLIENT: Final = "io.modelcontextprotocol/clientInfo"
META_SERVER: Final = "io.modelcontextprotocol/serverInfo"

PARSE_ERROR: Final = -32700
INVALID_REQUEST: Final = -32600
METHOD_NOT_FOUND: Final = -32601
INVALID_PARAMS: Final = -32602
INTERNAL_ERROR: Final = -32603
UNSUPPORTED_VERSION: Final = -32022

SERVER_NAME: Final = "DocSearch"
TOOL_TITLES: Final[dict[str, str]] = {
    "search_documents": "Search documents",
    "read_page": "Read a page",
    "index_status": "Index status",
    "get_invoices": "List invoices",
    "get_contracts": "List contracts",
}
TOOL_ANNOTATIONS: Final[dict[str, object]] = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}


@dataclass(frozen=True, slots=True)
class ClientInfo:
    """The agent app's self-declared name and version. ``name`` is None when not sent."""

    name: str | None
    version: str


@dataclass(frozen=True, slots=True)
class ModernMeta:
    """The ``_meta`` block of a 2026-07-28 request: the requested version and the client."""

    version: str
    client: ClientInfo


def client_from(obj: object) -> ClientInfo:
    """Read ``{"name", "version"}`` from a clientInfo object; anything odd gives no name."""
    if not isinstance(obj, dict):
        return ClientInfo(None, "")
    name = obj.get("name")
    version = obj.get("version")
    return ClientInfo(
        name if isinstance(name, str) else None,
        version if isinstance(version, str) else "",
    )


def read_meta(params: object) -> ModernMeta | None:
    """The modern ``_meta`` of ``params``: a string version and a dict of capabilities.

    None when either is missing or of the wrong type (the caller answers -32602).
    """
    if not isinstance(params, dict):
        return None
    meta = params.get("_meta")
    if not isinstance(meta, dict):
        return None
    version = meta.get(META_VERSION)
    capabilities = meta.get(META_CAPABILITIES)
    if not isinstance(version, str) or not isinstance(capabilities, dict):
        return None
    return ModernMeta(version, client_from(meta.get(META_CLIENT)))


def server_meta() -> dict[str, object]:
    """The ``_meta`` block that every modern result carries: the server's name and version."""
    return {META_SERVER: {"name": SERVER_NAME, "version": __version__}}


def modern_fields() -> dict[str, object]:
    """The fields every 2026-07-28 result carries."""
    return {"resultType": "complete", "_meta": server_meta()}


def result(request_id: object, payload: Mapping[str, object]) -> dict[str, object]:
    """A JSON-RPC success reply."""
    return {"jsonrpc": "2.0", "id": request_id, "result": dict(payload)}


def error(
    request_id: object,
    code: int,
    message: str,
    data: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """A JSON-RPC error reply. ``data`` is optional."""
    body: dict[str, object] = {"code": code, "message": message}
    if data is not None:
        body["data"] = dict(data)
    return {"jsonrpc": "2.0", "id": request_id, "error": body}


def valid_id(value: object) -> bool:
    """A JSON-RPC request id: a string or an integer (a bool is not an id)."""
    return isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))


def tool_definition(tool: Tool) -> dict[str, object]:
    """The entry of ``tools/list`` for one tool (read-only annotations, title, schema)."""
    return {
        "name": tool.name,
        "title": TOOL_TITLES.get(tool.name, tool.name),
        "description": tool.description,
        "inputSchema": dict(tool.input_schema()),
        "annotations": dict(TOOL_ANNOTATIONS),
    }
