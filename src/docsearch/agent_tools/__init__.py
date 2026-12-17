"""Agent tools: the read-only tools an AI agent may call, as plain Python data (M12-T02, D-086).

The tools sit over the services. They take the caller's ``AgentAccess`` on every call and
return :class:`ToolResult` values. Nothing here speaks MCP or JSON: the MCP server (M12-T03)
only frames these results. Nothing calls the package yet.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.agent_tools.base import (
    DEFAULT_LIMIT,
    DOCUMENT_CONTENT_NOTICE,
    MAX_LIMIT,
    Tool,
    ToolInputError,
    ToolRegistry,
    ToolResult,
)
from docsearch.agent_tools.invoices_tool import InvoicesTool
from docsearch.agent_tools.read_page_tool import MAX_PAGE_CHARS, ReadPageTool
from docsearch.agent_tools.search_tool import SearchDocumentsTool
from docsearch.agent_tools.shaping import DETAIL_KEYS
from docsearch.agent_tools.status_tool import IndexStatusTool
from docsearch.services.invoices import InvoiceService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService

__all__ = [
    "DEFAULT_LIMIT",
    "DETAIL_KEYS",
    "DOCUMENT_CONTENT_NOTICE",
    "MAX_LIMIT",
    "MAX_PAGE_CHARS",
    "IndexStatusTool",
    "InvoicesTool",
    "ReadPageTool",
    "SearchDocumentsTool",
    "Tool",
    "ToolInputError",
    "ToolRegistry",
    "ToolResult",
    "build_registry",
]


def build_registry(
    *,
    search: SearchService,
    pages: PageTextService,
    status: StatusService,
    roots: Sequence[Path],
    invoices: InvoiceService,
) -> ToolRegistry:
    """The registry of the four tools: search, read page, index status, then invoices."""
    tools: list[Tool] = [
        SearchDocumentsTool(search, roots),
        ReadPageTool(pages, roots),
        IndexStatusTool(status),
        InvoicesTool(invoices),
    ]
    return ToolRegistry(tools)
