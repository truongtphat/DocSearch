# README MCP demo GIF

`.venv\Scripts\python .claude/skills/docsearch-gui-screenshot/scripts/mcp_demo_gif.py --out docs/img/gui/readme-mcp-demo.gif`

- Builds and indexes the fictional showcase archive (`showcase_text.py`, D-108), approves one fictional agent app for file details only, and sends `search_documents` (query `hop dong`) and `index_status` through a real in-process MCP session (`docsearch.mcp.server.build_session`).
- Every server line in the GIF and the agent's answer are made from those two replies; only the chat window is drawn (Pillow, Cascadia Mono or Consolas). No AI model is called.
- Options: `--work-parent` (default `C:/Demo`; the temp archive, removed at the end).
- Prints `OK <file> <n> frames <KB> KB`; `NO-RESULT hop dong` or `mcp demo run failed: …` and exit 1; exit 2 for bad arguments.
- Look at the last frame before committing. Re-record when the MCP replies or the tool names change.
- Tests: `tests/test_mcp_demo_gif.py` (helpers, frame size, one end-to-end run, about 10 s).
