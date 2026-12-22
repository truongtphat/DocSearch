"""Tests for the scale names and the screenshot matrix (M14-T20). No real run is started here."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import gui_shots  # noqa: E402 - the harness lives in ../scripts, not in an importable package
import shot_base  # noqa: E402 - the harness lives in ../scripts, not in an importable package
import shot_matrix  # noqa: E402 - the harness lives in ../scripts, not in an importable package

Runner = shot_matrix.Runner
SIX_SIZES = {
    (100, False): (1366, 768),
    (100, True): (1366, 768),
    (125, False): (1536, 864),
    (125, True): (1536, 864),
    (150, False): (1280, 720),
    (150, True): (1280, 720),
}


def _completed(args: Sequence[str], code: int) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(list(args), code, stdout="", stderr="")


def _scale_of(args: Sequence[str]) -> int:
    return int(args[args.index("--scale") + 1])


def test_shot_name_puts_the_scale_after_the_screen_and_the_dark_suffix() -> None:
    assert gui_shots.shot_name("vi", "overview", scale=125) == "vi-overview-125.png"
    assert gui_shots.shot_name("vi", "overview", dark=True, scale=150) == "vi-overview-dark-150.png"
    assert gui_shots.shot_name("en", "search-preview-word", dark=True, scale=125) == (
        "en-search-preview-word-dark-125.png"
    )


def test_shot_name_for_100_percent_is_unchanged() -> None:
    assert gui_shots.shot_name("vi", "overview", scale=100) == "vi-overview.png"
    assert gui_shots.shot_name("vi", "overview", dark=True, scale=100) == "vi-overview-dark.png"


def test_expected_names_with_a_scale_have_the_same_screens() -> None:
    plain = gui_shots.expected_names("en")
    scaled = gui_shots.expected_names("en", scale=150)
    assert len(scaled) == len(plain)
    assert all(name.endswith("-150.png") for name in scaled)
    assert scaled[0] == "en-overview-150.png"


@pytest.mark.parametrize(("scale", "text"), [(100, "1"), (125, "1.25"), (150, "1.5")])
def test_scale_factor_text_for_each_scale(scale: int, text: str) -> None:
    assert shot_base.scale_factor_text(scale) == text


def test_scale_option_defaults_to_100_and_accepts_the_three_scales() -> None:
    parser = gui_shots.build_parser()
    assert parser.parse_args([]).scale == 100
    assert parser.parse_args(["--scale", "125"]).scale == 125
    assert parser.parse_args(["--scale", "150"]).scale == 150


def test_scale_option_rejects_other_values() -> None:
    with pytest.raises(SystemExit) as caught:
        gui_shots.build_parser().parse_args(["--scale", "110"])
    assert caught.value.code == 2


def test_one_language_gives_six_combinations_with_their_sizes() -> None:
    runs = shot_matrix.build_runs(("vi",))
    assert len(runs) == 6
    assert {(run.scale, run.dark): run.size for run in runs} == SIX_SIZES


def test_two_languages_give_twelve_combinations() -> None:
    runs = shot_matrix.build_runs(("vi", "en"))
    assert len(runs) == 12
    assert {run.lang for run in runs} == {"vi", "en"}
    assert len({(run.lang, run.scale, run.dark) for run in runs}) == 12


def test_run_args_carry_language_scale_size_and_theme(tmp_path: Path) -> None:
    run = shot_matrix.Run("en", 125, True)
    args = shot_matrix.run_args(run, tmp_path)
    assert args[0].endswith("gui_shots.py")
    assert args[args.index("--lang") + 1] == "en"
    assert args[args.index("--scale") + 1] == "125"
    assert args[args.index("--size") + 1] == "1536x864"
    assert "--dark" in args
    assert "--dark" not in shot_matrix.run_args(shot_matrix.Run("en", 125, False), tmp_path)


def test_dry_run_prints_every_combination_and_starts_no_run(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[Sequence[str]] = []

    def recording(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return _completed(args, 0)

    assert shot_matrix.main(["--langs", "vi,en", "--dry-run"], runner=recording) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 12
    assert lines[0] == "vi-100-light 1366x768"
    assert lines[-1] == "en-150-dark 1280x720"
    assert calls == []


def test_run_matrix_returns_1_and_names_the_run_when_one_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[Sequence[str]] = []

    def failing_125(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return _completed(args, 1 if _scale_of(args) == 125 else 0)

    runs = shot_matrix.build_runs(("vi",))
    assert shot_matrix.run_matrix(runs, tmp_path / "out", runner=failing_125) == 1
    assert len(calls) == 6
    output = capsys.readouterr().out
    assert "FAIL vi-125-light exit 1" in output
    assert "OK vi-100-light" in output
    assert (tmp_path / "out").is_dir()


def test_run_matrix_returns_0_when_every_run_succeeds(tmp_path: Path) -> None:
    def all_good(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        return _completed(args, 0)

    runs = shot_matrix.build_runs(("vi",))
    assert shot_matrix.run_matrix(runs, tmp_path, runner=all_good) == 0


def test_run_matrix_runs_at_most_three_at_a_time(tmp_path: Path) -> None:
    lock = threading.Lock()
    state = {"now": 0, "peak": 0}

    def slow(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
        with lock:
            state["now"] += 1
            state["peak"] = max(state["peak"], state["now"])
        time.sleep(0.02)
        with lock:
            state["now"] -= 1
        return _completed(args, 0)

    runs = shot_matrix.build_runs(("vi", "en"))
    assert shot_matrix.run_matrix(runs, tmp_path, runner=slow) == 0
    assert 1 <= state["peak"] <= shot_matrix.MAX_PARALLEL


def test_bad_languages_are_a_usage_error_with_exit_code_2() -> None:
    with pytest.raises(SystemExit) as caught:
        shot_matrix.build_parser().parse_args(["--langs", "vi,fr"])
    assert caught.value.code == 2
