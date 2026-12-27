"""Tests for the drawing of the README AI demo."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import mcp_demo_draw as draw  # noqa: E402 - the harness lives in ../scripts, not in a package

pytestmark = pytest.mark.gui

TEXT = draw.ChatText("Question?", "query", "a.pdf", "x", "A quote.", "An answer.", "a.pdf", "foot")


def test_wrap_breaks_at_spaces_and_keeps_every_word() -> None:
    font = draw.ChatCanvas(TEXT).body
    lines = draw.wrap("one two three four", font, font.getlength("one two "))
    assert len(lines) > 1
    assert " ".join(lines) == "one two three four"
    assert draw.wrap("", font, 100) == []


def test_each_step_adds_something_to_the_same_size_picture() -> None:
    canvas = draw.ChatCanvas(TEXT)
    steps = (
        draw.Shown(0),
        draw.Shown(9),
        draw.Shown(9, searching=True),
        draw.Shown(9, searching=True, found=True),
        draw.Shown(9, searching=True, found=True, answer=10),
    )
    images = [canvas.frame(step) for step in steps]
    assert {image.size for image in images} == {(draw.WIDTH, draw.HEIGHT)}
    assert len({image.tobytes() for image in images}) == len(steps)
