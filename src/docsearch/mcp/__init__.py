"""MCP server for AI agent apps: JSON-RPC over stdin and stdout (M12-T03, D-086, D-088).

The server is stdlib only and offline. It speaks the 2026-07-28 revision and the 2025-11-25 one,
checks agent access on every call and writes one audit line per tool call. Run it with
``python -m docsearch.mcp``; the ``docsearch mcp serve`` command (M12-T04) calls the same ``main``.
"""

from __future__ import annotations

from docsearch.mcp.server import serve

__all__ = ["serve"]
