"""Record the README GIF of an AI app that answers a question with DocSearch (MCP).

Needs the project venv (it imports ``docsearch``, ``docsearch_testkit`` and Pillow)::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/mcp_demo_gif.py \
        --out docs/img/gui/readme-mcp-demo.gif

The fictional showcase archive is built and indexed, one fictional agent app is approved with
document text, and one ``search_documents`` call goes through a real MCP session. The file, folder,
page and quoted sentence in the GIF come from that reply. The chat window is drawn
(``mcp_demo_draw.py``) and the answer's wording is written here, as no AI model is called; the run
fails when the quoted sentence no longer holds the facts of the answer. The work folder goes under
``--work-parent`` (default ``C:/Demo``) and is removed at the end. Exit codes: 0 written, 1 failed
run, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from demo_gif import Frame, write_gif
from mcp_demo_draw import ChatCanvas, ChatText, Shown
from showcase_stage import DEFAULT_WORK_PARENT, indexed_archive

from docsearch.common.errors import DocSearchError
from docsearch.domain.agent import WARNING_VERSION
from docsearch.gui.container import config_loader, config_saver
from docsearch.mcp.server import build_session
from docsearch.services.agent_access import AgentAccessService

QUERY = "cham thanh toan"  # "late payment", typed without accents
QUESTION = "What happens if we pay the office rent late?"
ANSWER = (
    "If the rent is more than 15 days late, you pay 0.05% interest per day on the overdue amount."
)
ANSWER_FACTS = ("15 ngày", "0,05%")  # the quoted sentence must say them
FOOTER = "Real DocSearch result on fictional files. Chat window and answer are illustrated."
AGENT_APP = "Example Agent"
AGENT_VERSION = "1.0"
TYPE_MS, SEARCH_MS, FOUND_MS, END_MS = 60, 1100, 2200, 5000
ASKED_MS = 700
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

Reply = Mapping[str, Any]


def quoted_sentence(snippet: Reply) -> str:
    """The sentence of the snippet that holds its first highlight."""
    text = str(snippet["text"])
    start = int(snippet["highlights"][0][0])
    begin = 0
    for gap in SENTENCE_END.finditer(text):
        if gap.end() > start:
            return text[begin : gap.start()]
        begin = gap.end()
    return text[begin:]


def chat_text(search: Reply) -> ChatText:
    """The texts of the chat, from the best hit of the reply."""
    hit = search["hits"][0]
    quote = quoted_sentence(hit["snippet"])
    if not all(fact in quote for fact in ANSWER_FACTS):
        raise DocSearchError("the quoted sentence does not support the demo answer")
    name, page = str(hit["file_name"]), int(hit["page"])
    return ChatText(
        question=QUESTION,
        query=QUERY,
        file_name=name,
        place=f"{hit['folder']} · page {page}",
        quote=quote,
        answer=ANSWER,
        source=f"Source: {name}, page {page}",
        footer=FOOTER,
    )


def build_frames(text: ChatText) -> list[Frame]:
    """The whole demo: the question typed, the search, the result, the answer typed."""
    canvas = ChatCanvas(text)
    asked, answered = len(text.question), len(text.answer)
    steps = [(Shown(end), TYPE_MS) for end in range(2, asked, 2)]
    steps += [
        (Shown(asked), ASKED_MS),
        (Shown(asked, searching=True), SEARCH_MS),
        (Shown(asked, searching=True, found=True), FOUND_MS),
    ]
    steps += [(Shown(asked, True, True, end), TYPE_MS) for end in range(4, answered, 4)]
    steps.append((Shown(asked, True, True, answered), END_MS))
    return [Frame(canvas.frame(shown), ms) for shown, ms in steps]


def call_search(parent: Path) -> Reply:
    """Index the fictional archive, approve one fictional app, return the real search reply."""
    with indexed_archive(parent, "en") as (_settings, config_file):
        access = AgentAccessService(load=config_loader(config_file), save=config_saver(config_file))
        access.enable(WARNING_VERSION)
        access.seen(AGENT_APP, AGENT_VERSION)
        access.approve(AGENT_APP, allow_text=True, accepted_version=WARNING_VERSION)
        session = build_session(config_file)
        client = {"name": AGENT_APP, "version": AGENT_VERSION}
        init = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
        session.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init})
        session.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return _tool(session.handle, 2, "search_documents", {"query": QUERY})


def _tool(handle: Any, request_id: int, name: str, arguments: dict[str, object]) -> Reply:
    params = {"name": name, "arguments": arguments}
    reply = handle({"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": params})
    result = reply.get("result") if isinstance(reply, dict) else None
    if not isinstance(result, dict) or result.get("isError") or "structuredContent" not in result:
        raise DocSearchError(f"the {name} call failed")
    content: Reply = result["structuredContent"]
    return content


def build_parser() -> argparse.ArgumentParser:
    """The command line of the MCP demo recorder."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="GIF file to write")
    parser.add_argument(
        "--work-parent", type=Path, default=DEFAULT_WORK_PARENT, help="folder for the temp corpus"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the recorder; returns the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        search = call_search(args.work_parent)
        if not search["hits"]:
            print(f"NO-RESULT {QUERY}")
            return shots.EXIT_FAIL
        frames = build_frames(chat_text(search))
    except DocSearchError as exc:
        sys.stderr.write(f"mcp demo run failed: {exc}\n")
        return shots.EXIT_FAIL
    out: Path = args.out
    size = write_gif(frames, out)
    print(f"OK {out.name} {len(frames)} frames {size // 1024} KB")
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
