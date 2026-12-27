# README AI demo GIF

`.venv\Scripts\python .claude/skills/docsearch-gui-screenshot/scripts/mcp_demo_gif.py --out docs/img/gui/readme-mcp-demo.gif`

- Builds and indexes the fictional showcase archive (`showcase_text.py`, D-108), approves one fictional agent app **with document text**, and sends one `search_documents` call through a real in-process MCP session (`docsearch.mcp.server.build_session`).
- The file, folder, page and quoted sentence come from that reply. The chat window is drawn (`mcp_demo_draw.py`, the app's fonts) and the answer is a constant, `ANSWER`: no AI model is called, and the footer says so. If you change the question or the archive, keep `ANSWER` true to the quote and update `ANSWER_FACTS`.
- 1200x675 with a thin border, the same as `readme-demo.gif` (D-126); keep both sizes equal.
- Options: `--work-parent` (default `C:/Demo`; the temp archive, removed at the end).
- Prints `OK <file> <n> frames <KB> KB`; `NO-RESULT <query>` or `mcp demo run failed: ...` and exit 1; exit 2 for bad arguments.
- Look at the last frame before committing. Re-record when the search reply changes.
- Tests: `tests/test_mcp_demo_gif.py` (helpers, frame size, one end-to-end run, about 10 s).
