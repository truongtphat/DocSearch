"""Record the README demo GIF of an AI agent searching DocSearch through the MCP tool server.

Needs the project venv (it imports ``docsearch``, ``docsearch_testkit`` and Pillow)::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/mcp_demo_gif.py \
        --out docs/img/gui/readme-mcp-demo.gif

The fictional screenshot corpus is built and indexed, one fictional agent app is approved for file
details only, and two tool calls (``search_documents``, ``index_status``) go through a real MCP
session. Every line the server "returns" in the GIF, and the agent's answer, is made from those
real replies; only the chat window is drawn. The work folder goes under ``--work-parent``
(default ``C:/Demo``) and is removed at the end. Exit codes: 0 written, 1 failed run, 2 bad
arguments.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.domain.enums import RunKind
from docsearch.gui.container import config_loader, config_saver
from docsearch.mcp.server import build_session
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.indexing import IndexingService

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from demo_gif import Frame, write_gif

QUERY = "hop dong"
QUESTION = f'Which of my files are about "{QUERY}"?'
AGENT_APP = "Example Agent"
AGENT_VERSION = "1.0"
MAX_FILES = 5
DEFAULT_WORK_PARENT = Path("C:/Demo")
WIDTH, HEIGHT = 960, 520
MARGIN, LINE_H, FONT_PX = 24, 25, 17
FONT_FILES = ("CascadiaMono.ttf", "consola.ttf")
BG, BAR, TEXT, DIM = (24, 26, 33), (40, 43, 54), (220, 223, 228), (128, 134, 150)
ACCENT, GOOD, YOU = (229, 160, 90), (120, 200, 140), (130, 170, 255)
TYPE_MS, STEP_MS, HOLD_MS, END_MS = 45, 700, 1200, 4500
FOOTER = "DocSearch replies are real (fictional sample files). File details only, no text."
EXIT_USAGE = 2

Reply = Mapping[str, Any]


@dataclass(frozen=True)
class Line:
    """One line of the chat window and its colour."""

    text: str
    colour: tuple[int, int, int] = TEXT


def page_ranges(pages: Iterable[int]) -> str:
    """``[3, 1, 2, 5]`` → ``"pages 1-3, 5"``; one page → ``"page 1"``."""
    nums = sorted(set(pages))
    parts: list[str] = []
    start = prev = nums[0]
    for n in [*nums[1:], -1]:
        if n != prev + 1:
            parts.append(str(start) if start == prev else f"{start}-{prev}")
            start = n
        prev = n
    return ("page " if len(nums) == 1 else "pages ") + ", ".join(parts)


def files_of(hits: Sequence[Reply]) -> list[tuple[str, str, str]]:
    """(file name, folder, pages) per file, in the order the hits rank them."""
    order: dict[tuple[str, str], list[int]] = {}
    for hit in hits:
        order.setdefault((str(hit["file_name"]), str(hit["folder"])), []).append(int(hit["page"]))
    return [(name, folder, page_ranges(pages)) for (name, folder), pages in order.items()]


def reply_lines(search: Reply, status: Reply) -> tuple[list[Line], list[Line]]:
    """The tool-result lines of the search and of the status reply."""
    files = files_of(search["hits"])
    found = [Line(f"  └ {search['total']} matching pages · file names, folders, pages", DIM)]
    for name, folder, pages in files[:MAX_FILES]:
        found.append(Line(f"    {name:<26.26} {folder:<20.20} {pages}"))
    states = status["files_by_state"]
    ready = f"{states['complete']} files ready · {states['ocr_pending']} waiting for OCR"
    return found, [Line(f"  └ {ready} · {status['pages']} pages", DIM)]


def answer_text(search: Reply, status: Reply) -> str:
    """The agent's answer, built only from the two replies."""
    files = files_of(search["hits"])
    top = "; ".join(f"{name} ({pages})" for name, _, pages in files[:3])
    text = f"I found {search['total']} matching pages. The best matches: {top}."
    waiting = int(status["files_by_state"]["ocr_pending"])
    if waiting:
        text += f" {waiting} scanned file is still waiting for OCR, so there may be more."
    return text


def wrap(text: str, cols: int) -> list[str]:
    """``text`` split into lines of at most ``cols`` characters, at spaces."""
    lines, current = [], ""
    for word in text.split():
        if current and len(current) + 1 + len(word) > cols:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    return [*lines, current] if current else lines


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """A monospace Windows font with Vietnamese letters; Pillow's default as a last resort."""
    for name in FONT_FILES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


class Canvas:
    """Draws chat frames: a title bar, lines from the top, a footer."""

    def __init__(self) -> None:
        self.font = load_font(FONT_PX)
        self.cols = (WIDTH - 2 * MARGIN) // max(int(self.font.getlength("M")), 1)

    def frame(self, lines: Sequence[Line], ms: int) -> Frame:
        image = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, WIDTH, 40), fill=BAR)
        for i, colour in enumerate(((237, 106, 94), (245, 191, 79), (98, 197, 84))):
            draw.ellipse((16 + i * 22, 14, 28 + i * 22, 26), fill=colour)
        draw.text((90, 10), "AI agent app  ·  DocSearch MCP tool server", font=self.font, fill=DIM)
        for row, line in enumerate(lines):
            draw.text((MARGIN, 58 + row * LINE_H), line.text, font=self.font, fill=line.colour)
        draw.text((MARGIN, HEIGHT - 34), FOOTER, font=self.font, fill=DIM)
        return Frame(image, ms)


def build_frames(search: Reply, status: Reply, canvas: Canvas) -> list[Frame]:
    """The whole demo: question typed, two tool calls with replies, answer typed."""
    frames: list[Frame] = []
    shown: list[Line] = []
    for end in range(2, len(QUESTION) + 2, 2):
        frames.append(canvas.frame([Line("> " + QUESTION[:end], YOU)], TYPE_MS))
    shown.append(Line("> " + QUESTION, YOU))
    frames.append(canvas.frame(shown, HOLD_MS))
    found, ready = reply_lines(search, status)
    steps = (
        [Line(""), Line(f'● docsearch · search_documents  query: "{QUERY}"', ACCENT)],
        found,
        [Line(""), Line("● docsearch · index_status", ACCENT)],
        ready,
    )
    for step in steps:
        shown.extend(step)
        frames.append(canvas.frame(shown, STEP_MS))
    shown.append(Line(""))
    words = answer_text(search, status).split()
    for count in range(3, len(words) + 3, 3):
        typed = wrap(" ".join(words[:count]), canvas.cols - 2)
        frames.append(canvas.frame([*shown, *(Line("  " + t, GOOD) for t in typed)], TYPE_MS * 3))
    answer = wrap(answer_text(search, status), canvas.cols - 2)
    frames.append(canvas.frame([*shown, *(Line("  " + t, GOOD) for t in answer)], END_MS))
    return frames


def call_tools(work: Path) -> tuple[Reply, Reply]:
    """Build and index the corpus, approve one fictional app, return the two real replies."""
    os.environ[ENV_DATA_DIR] = str(work / "data")
    shots._quiet_library_logs()
    docs = work / "docs"
    shots.build_corpus(work, docs)
    settings = Settings(roots=(docs,), ui_language="en")
    config_file = work / "config.toml"
    write_settings(settings, config_file)
    IndexingService(settings).run(RunKind.MANUAL)
    access = AgentAccessService(load=config_loader(config_file), save=config_saver(config_file))
    access.enable(WARNING_VERSION)
    access.seen(AGENT_APP, AGENT_VERSION)
    access.approve(AGENT_APP, allow_text=False, accepted_version=WARNING_VERSION)
    session = build_session(config_file)
    client = {"name": AGENT_APP, "version": AGENT_VERSION}
    init = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
    session.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init})
    session.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
    replies = [
        _tool(session.handle, 2, "search_documents", {"query": QUERY}),
        _tool(session.handle, 3, "index_status", {}),
    ]
    return replies[0], replies[1]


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
    parent: Path = args.work_parent
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=shots.WORK_PREFIX, dir=parent))
    try:
        search, status = call_tools(work)
    except DocSearchError as exc:
        sys.stderr.write(f"mcp demo run failed: {exc}\n")
        return shots.EXIT_FAIL
    finally:
        if not shots.remove_work(work):
            sys.stderr.write(f"warning: could not remove the work folder {work.name}\n")
    if not search["hits"]:
        print(f"NO-RESULT {QUERY}")
        return shots.EXIT_FAIL
    frames = build_frames(search, status, Canvas())
    out: Path = args.out
    size = write_gif(frames, out)
    print(f"OK {out.name} {len(frames)} frames {size // 1024} KB")
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
