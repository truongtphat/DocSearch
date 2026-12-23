"""Tests for the README picture tool."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import readme_shots  # noqa: E402 - the harness lives in ../scripts, not in a package

pytestmark = pytest.mark.gui


def test_framed_has_transparent_corners_and_an_unchanged_middle() -> None:
    result = readme_shots.framed(Image.new("RGB", (200, 120), (10, 20, 30)))
    assert result.getpixel((0, 0))[3] == 0  # type: ignore[index]
    assert result.getpixel((100, 60)) == (10, 20, 30, 255)


def test_end_to_end_writes_the_three_pictures_and_cleans_up(
    tmp_path: Path, run_tool: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    out, work = tmp_path / "out", tmp_path / "work"

    done = run_tool("readme_shots.py", "--out", str(out), "--work-parent", str(work))

    assert done.returncode == 0, done.stderr
    assert {p.name for p in out.iterdir()} == {
        "readme-search.png",
        "readme-word-preview.png",
        "readme-overview.png",
    }
    assert list(work.iterdir()) == []
