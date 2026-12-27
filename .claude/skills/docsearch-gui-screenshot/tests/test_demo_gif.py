"""Tests for the README demo GIF recorder: helpers, arguments, one end-to-end run."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import demo_gif  # noqa: E402 - the harness lives in ../scripts, not in an importable package

pytestmark = pytest.mark.gui


def test_typing_steps_add_one_letter_at_a_time() -> None:
    assert demo_gif.typing_steps("Công") == ["C", "Cô", "Côn", "Công"]


def test_typing_steps_of_empty_text_is_empty() -> None:
    assert demo_gif.typing_steps("") == []


def test_scaled_keeps_aspect_ratio() -> None:
    image = demo_gif.scaled(Image.new("RGB", (1366, 768)), 960)
    assert image.size == (960, 540)


def test_scaled_never_enlarges() -> None:
    assert demo_gif.scaled(Image.new("RGB", (400, 300)), 960).size == (400, 300)


def test_bordered_changes_only_the_edge() -> None:
    image = Image.new("RGB", (40, 20), "white")
    result = demo_gif.bordered(image)
    assert result.size == image.size
    assert result.getpixel((0, 0)) == result.getpixel((39, 19)) == demo_gif.BORDER
    assert result.getpixel((1, 1)) == image.getpixel((0, 0)) == (255, 255, 255)


def test_write_gif_writes_every_frame_with_its_duration(tmp_path: Path) -> None:
    frames = [
        demo_gif.Frame(Image.new("RGB", (40, 20), colour), ms)
        for colour, ms in (("white", 100), ("red", 200), ("blue", 300))
    ]
    out = tmp_path / "sub" / "demo.gif"

    size = demo_gif.write_gif(frames, out)

    assert size == out.stat().st_size > 0
    with Image.open(out) as gif:
        assert sum(1 for _ in ImageSequence.Iterator(gif)) == 3
        gif.seek(2)
        assert gif.info["duration"] == 300


def test_write_gif_refuses_no_frames(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no frames"):
        demo_gif.write_gif([], tmp_path / "x.gif")


def test_out_is_required() -> None:
    with pytest.raises(SystemExit) as exit_info:
        demo_gif.build_parser().parse_args([])
    assert exit_info.value.code == 2


def test_default_arguments() -> None:
    args = demo_gif.build_parser().parse_args(["--out", "d.gif"])
    assert (args.lang, args.width, args.work_parent) == ("en", 1200, Path("C:/Demo"))


def test_too_narrow_is_a_usage_error(tmp_path: Path) -> None:
    code = demo_gif.main(["--out", str(tmp_path / "d.gif"), "--width", "50"])
    assert code == demo_gif.EXIT_USAGE


def test_end_to_end_writes_a_gif_and_removes_the_work_folder(
    tmp_path: Path, run_tool: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    out = tmp_path / "demo.gif"
    work_parent = tmp_path / "work"

    done = run_tool("demo_gif.py", "--out", str(out), "--work-parent", str(work_parent))

    assert done.returncode == 0, done.stderr
    with Image.open(out) as gif:
        assert sum(1 for _ in ImageSequence.Iterator(gif)) >= 5
        assert gif.width == 1200
    assert list(work_parent.iterdir()) == []
    assert done.stdout.startswith("OK demo.gif ")


def test_palette_keeps_white_and_a_small_coloured_mark() -> None:
    """The white cards stay white and the green status dot stays green in a busy picture."""
    image = Image.effect_noise((200, 200), 90).convert("RGB")
    image.paste((255, 255, 255), (0, 0, 200, 100))
    image.paste((22, 128, 61), (10, 150, 14, 154))

    result = demo_gif.to_palette(image, demo_gif.shared_palette([image])).convert("RGB")

    assert result.getpixel((50, 50)) == (255, 255, 255)
    red, green, blue = result.getpixel((12, 152))  # type: ignore[misc]
    assert green > red + 60 and green > blue + 40
