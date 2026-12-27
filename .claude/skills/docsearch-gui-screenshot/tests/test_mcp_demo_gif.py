"""Tests for the README AI demo GIF recorder: helpers, frames, one end-to-end run."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageSequence

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import mcp_demo_draw as draw  # noqa: E402 - the harness lives in ../scripts, not in a package
import mcp_demo_gif as demo  # noqa: E402

from docsearch.common.errors import DocSearchError  # noqa: E402

pytestmark = pytest.mark.gui

CLAUSE = "Nếu chậm thanh toán quá 15 ngày, chịu lãi 0,05% mỗi ngày."


def _search(clause: str = CLAUSE) -> dict[str, Any]:
    text = f"Trả đúng hạn. {clause} Điều 5."
    start = text.index(clause) + 4
    snippet = {"text": text, "highlights": [[start, start + 5]]}
    hit = {"file_name": "a.pdf", "folder": "x", "page": 2, "snippet": snippet}
    return {"total": 1, "hits": [hit]}


@pytest.mark.parametrize(("start", "sentence"), [(0, "One two."), (9, "Three four."), (21, "Five")])
def test_quoted_sentence_is_the_one_with_the_highlight(start: int, sentence: str) -> None:
    snippet = {"text": "One two. Three four. Five", "highlights": [[start, start + 1]]}
    assert demo.quoted_sentence(snippet) == sentence


def test_chat_text_takes_file_page_and_quote_from_the_reply() -> None:
    text = demo.chat_text(_search())
    assert (text.file_name, text.place, text.quote) == ("a.pdf", "x · page 2", CLAUSE)
    assert text.source == "Source: a.pdf, page 2"


def test_an_answer_the_quote_does_not_support_is_refused() -> None:
    with pytest.raises(DocSearchError, match="does not support"):
        demo.chat_text(_search("Nếu chậm thanh toán thì báo trước."))


def test_frames_have_the_size_of_the_other_demo_and_end_with_a_long_hold() -> None:
    frames = demo.build_frames(demo.chat_text(_search()))
    assert {f.image.size for f in frames} == {(1200, 675)}
    assert frames[-1].ms == demo.END_MS


def test_out_is_required() -> None:
    with pytest.raises(SystemExit) as exit_info:
        demo.build_parser().parse_args([])
    assert exit_info.value.code == 2


def test_end_to_end_writes_a_gif_and_removes_the_work_folder(
    tmp_path: Path, run_tool: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    out = tmp_path / "mcp.gif"
    work_parent = tmp_path / "work"

    done = run_tool("mcp_demo_gif.py", "--out", str(out), "--work-parent", str(work_parent))

    assert done.returncode == 0, done.stderr
    with Image.open(out) as gif:
        assert sum(1 for _ in ImageSequence.Iterator(gif)) >= 10
        assert gif.size == (draw.WIDTH, draw.HEIGHT)
    assert list(work_parent.iterdir()) == []
    assert done.stdout.startswith("OK mcp.gif ")
