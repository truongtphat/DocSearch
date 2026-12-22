"""Tests for the constants, names and data types of the screenshot tool (M14-T20)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_base  # noqa: E402 - the harness lives in ../scripts, not in an importable package


def test_the_three_scales_and_100_percent_as_the_default() -> None:
    assert shot_base.SCALES == (100, 125, 150)
    assert shot_base.DEFAULT_SCALE in shot_base.SCALES


def test_shot_set_names_put_the_dark_suffix_and_then_the_scale(tmp_path: Path) -> None:
    shots = shot_base.ShotSet(out=tmp_path, lang="en", dark=True, scale=125)
    assert shots.name("overview") == "en-overview-dark-125.png"


def test_shot_set_at_the_default_scale_keeps_the_plain_names(tmp_path: Path) -> None:
    shots = shot_base.ShotSet(out=tmp_path, lang="vi", dark=False)
    assert shots.name("search") == "vi-search.png"


def test_expected_names_hold_one_unique_name_per_screen() -> None:
    names = shot_base.expected_names("vi", scale=150)
    assert len(names) == len(shot_base.SCREENS)
    assert len(set(names)) == len(names)
    assert names[0] == shot_base.shot_name("vi", shot_base.SCREENS[0], scale=150)


def test_shot_name_scale_part_comes_before_the_extension() -> None:
    assert shot_base.shot_name("vi", "wizard-start", dark=True, scale=150).endswith("-dark-150.png")
