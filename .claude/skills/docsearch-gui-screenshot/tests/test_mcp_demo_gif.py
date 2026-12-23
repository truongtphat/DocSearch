"""Tests for the README MCP demo GIF recorder: helpers, frames, one end-to-end run."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import mcp_demo_gif as demo  # noqa: E402 - the harness lives in ../scripts, not in a package
import showcase_stage  # noqa: E402

pytestmark = pytest.mark.gui

SEARCH = {
    "total": 4,
    "hits": [
        {"file_name": "a.pdf", "folder": "x", "page": 2},
        {"file_name": "b.docx", "folder": "y", "page": 1},
        {"file_name": "a.pdf", "folder": "x", "page": 1},
        {"file_name": "a.pdf", "folder": "x", "page": 4},
    ],
}
STATUS = {"files_by_state": {"complete": 3, "ocr_pending": 1}, "pages": 9}


@pytest.mark.parametrize(
    ("pages", "text"),
    [([1], "page 1"), ([3, 1, 2], "pages 1-3"), ([5, 1, 2], "pages 1-2, 5"), ([2, 2], "page 2")],
)
def test_page_ranges(pages: list[int], text: str) -> None:
    assert demo.page_ranges(pages) == text


def test_files_keep_rank_order_and_group_pages() -> None:
    assert demo.files_of(SEARCH["hits"]) == [  # type: ignore[arg-type]
        ("a.pdf", "x", "pages 1-2, 4"),
        ("b.docx", "y", "page 1"),
    ]


def test_answer_uses_only_the_replies() -> None:
    text = demo.answer_text(SEARCH, STATUS)
    assert text.startswith("I found 4 matching pages.")
    assert "a.pdf (pages 1-2, 4); b.docx (page 1)" in text
    assert "1 scanned file is still waiting for OCR" in text


def test_answer_without_ocr_backlog_says_nothing_about_ocr() -> None:
    status = {"files_by_state": {"complete": 3, "ocr_pending": 0}, "pages": 9}
    assert "OCR" not in demo.answer_text(SEARCH, status)


def test_wrap_breaks_at_spaces() -> None:
    assert demo.wrap("one two three four", 9) == ["one two", "three", "four"]
    assert demo.wrap("", 9) == []


def test_frames_have_the_window_size_and_end_with_a_long_hold() -> None:
    frames = demo.build_frames(SEARCH, STATUS, demo.Canvas())
    assert {f.image.size for f in frames} == {(demo.WIDTH, demo.HEIGHT)}
    assert frames[-1].ms == demo.END_MS


def test_out_is_required() -> None:
    with pytest.raises(SystemExit) as exit_info:
        demo.build_parser().parse_args([])
    assert exit_info.value.code == 2


@pytest.fixture
def no_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    """These runs are not marked ``ocr``: the archive is built without its scanned file."""
    monkeypatch.setattr(showcase_stage, "ocr_ready", lambda: False)


@pytest.mark.usefixtures("no_ocr")
def test_end_to_end_writes_a_gif_and_removes_the_work_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "mcp.gif"
    work_parent = tmp_path / "work"

    code = demo.main(["--out", str(out), "--work-parent", str(work_parent)])

    assert code == 0, capsys.readouterr().out
    with Image.open(out) as gif:
        assert sum(1 for _ in ImageSequence.Iterator(gif)) >= 10
        assert gif.size == (demo.WIDTH, demo.HEIGHT)
    assert list(work_parent.iterdir()) == []
    assert capsys.readouterr().out.startswith("OK mcp.gif ")
