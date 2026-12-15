"""``python -m docsearch.mcp``: run the MCP server on stdin and stdout (M12-T03)."""

from __future__ import annotations

from docsearch.mcp.server import main

if __name__ == "__main__":
    raise SystemExit(main())
