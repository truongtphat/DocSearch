"""The parallel form of scripts/check.ps1: same steps, no test lost, GUI kept apart."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import parallel_check as pc  # noqa: E402 - the script lives in ../scripts, not in a package

SCRIPT = """$steps = @(
  @("lint", $py, @("-m","ruff","check")),
  @("imports", $linter, @()),
  @("tests", $py, @("-m","pytest","-q","-m","not gui"))
)
"""
FILES = [("tests/gui/test_a.py", 10), ("tests/gui/test_b.py", 10), ("tests/unit/test_c.py", 5)]


def test_steps_are_read_with_their_tool_and_arguments() -> None:
    steps = pc.read_steps(SCRIPT, "PY", "LINT")

    assert [(s.name, s.command, s.is_pytest) for s in steps] == [
        ("lint", ("PY", "-m", "ruff", "check"), False),
        ("imports", ("LINT",), False),
        ("tests", ("PY", "-m", "pytest", "-q", "-m", "not gui"), True),
    ]


def test_a_step_that_is_not_understood_is_an_error() -> None:
    broken = SCRIPT.replace("$linter, @()", "$other, @()")

    with pytest.raises(ValueError, match="2 of 3"):
        pc.read_steps(broken, "PY", "LINT")


def test_the_real_script_has_two_pytest_steps() -> None:
    text = (pc.REPO / "scripts" / "check.ps1").read_text(encoding="utf-8")

    steps = pc.read_steps(text, "PY", "LINT")

    assert [s.name for s in steps if s.is_pytest] == ["pytest", "pytest gui"]


@pytest.mark.parametrize("parts", [1, 2, 3, 10])
def test_cut_keeps_every_file_once_and_in_order(parts: int) -> None:
    files = [(f"t{i}", i + 1) for i in range(7)]

    chunks = pc.cut(files, parts)

    assert [path for chunk in chunks for path in chunk] == [path for path, _size in files]
    assert len(chunks) <= parts


def test_a_split_step_keeps_its_marker_and_never_mixes_gui_with_other_files() -> None:
    step = pc.Part("tests", ("PY", "-m", "pytest", "-m", "not gui"), is_pytest=True)

    chunks = pc.split_step(step, FILES, 2)

    named = [[arg for arg in c.command if arg.startswith("tests/")] for c in chunks]
    assert sorted(path for chunk in named for path in chunk) == [path for path, _size in FILES]
    assert all(len({path.startswith("tests/gui/") for path in chunk}) == 1 for chunk in named)
    assert all(c.command[:5] == step.command for c in chunks)


@pytest.mark.parametrize(
    ("output", "count"), [("x\n12 passed, 3 deselected in 1s\n", 12), ("no tests ran", 0), ("", 0)]
)
def test_passed_count(output: str, count: int) -> None:
    assert pc.passed_count(output) == count


@pytest.mark.parametrize(
    ("code", "is_pytest", "good"),
    [(0, False, True), (1, True, False), (5, True, True), (5, False, False)],
)
def test_only_pytest_may_select_nothing(
    monkeypatch: pytest.MonkeyPatch, code: int, is_pytest: bool, good: bool
) -> None:
    monkeypatch.setattr(subprocess, "call", lambda *_args, **_kwargs: code)

    assert pc.run_part(pc.Part("p", ("x",), is_pytest)) == pc.Outcome(good)


def test_dry_run_lists_every_step(capsys: pytest.CaptureFixture[str]) -> None:
    assert pc.main(["--dry-run"]) == 0

    names = capsys.readouterr().out.splitlines()
    assert {"ruff lint", "mypy", "imports", "plan lint", "mypy skill scripts"} <= set(names)
    assert any(name.startswith("pytest gui 1/") for name in names)


def test_the_worker_files_run_apart_and_no_file_is_lost() -> None:
    step = pc.Part("tests", ("PY", "-m", "pytest", "-m", "not gui"), is_pytest=True)
    files = pc._test_files()

    chunks, quiet = pc.pytest_parts([step], files, {})

    def paths(parts: list[pc.Part]) -> list[str]:
        return [word for part in parts for word in part.command if word.endswith(".py")]

    assert set(paths(quiet)) == pc.QUIET_FILES  # each one exists and is selected
    assert not pc.QUIET_FILES & set(paths(chunks))
    assert sorted(paths(chunks) + paths(quiet)) == sorted(path for path, _size in files)
    assert all("not gui" in part.command for part in (*chunks, *quiet))


def test_only_runs_the_named_parts_and_reports_a_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    good = pc.Part("good", (sys.executable, "-c", "pass"))
    bad = pc.Part("bad", (sys.executable, "-c", "raise SystemExit(1)"))
    assert pc.run_only([good, bad], ["good"]) == 0
    assert "PARTS OK: 1 of 2 parts" in capsys.readouterr().out
    assert pc.run_only([good, bad], ["good", "bad"]) == 1
    assert "PARTS FAILED" in capsys.readouterr().out


def test_only_refuses_an_unknown_part() -> None:
    assert pc.run_only([pc.Part("good", (sys.executable, "-c", "pass"))], ["other"]) == 2


def test_the_last_line_names_the_failed_parts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    bad = {"mypy", "pytest quiet"}
    monkeypatch.setattr(pc, "run_part", lambda part: pc.Outcome(part.name not in bad, 1))
    monkeypatch.setattr(pc, "TIMES_FILE", tmp_path / "cache" / "times.json")

    assert pc.main([]) == 1

    last = capsys.readouterr().out.splitlines()[-1]
    assert last == "failed parts: mypy, pytest quiet"


def test_the_longest_chunk_starts_first_and_no_file_is_lost() -> None:
    step = pc.Part("tests", ("PY", "-m", "pytest"), is_pytest=True)
    files = [(f"tests/unit/test_{i}.py", 100) for i in range(20)]
    times = {path: 10 for path, _size in files} | {"tests/unit/test_9.py": 5000}

    chunks, _quiet = pc.pytest_parts([step], files, {"tests": times})

    assert "tests/unit/test_9.py" in chunks[0].command
    assert [c.weight for c in chunks] == sorted((c.weight for c in chunks), reverse=True)
    named = [word for c in chunks for word in c.command if word.endswith(".py")]
    assert sorted(named) == sorted(path for path, _size in files)


def test_a_failed_part_keeps_its_old_times() -> None:
    steps = [pc.Part("pytest", (), is_pytest=True), pc.Part("pytest gui", (), is_pytest=True)]
    parts = [
        pc.Part("pytest 1/2", ("tests/a.py", "tests/b.py"), is_pytest=True),
        pc.Part("pytest gui 1/1", ("tests/a.py",), is_pytest=True),
    ]
    results = [pc.Outcome(True, 1, (("tests/a.py", 7),)), pc.Outcome(False, 1)]
    old = {"pytest gui": {"tests/a.py": 9}}

    assert pc.merge_times(old, steps, parts, results) == {
        "pytest": {"tests/a.py": 7, "tests/b.py": 0},
        "pytest gui": {"tests/a.py": 9},
    }


def test_a_pytest_part_reports_its_times(tmp_path: Path) -> None:
    test = tmp_path / "test_x.py"
    test.write_text("def test_x() -> None:\n    assert True\n", encoding="utf-8")
    command = (sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test))

    result = pc.run_part(pc.Part("p", command, is_pytest=True))

    assert (result.good, result.tests, len(result.times)) == (True, 1, 1)
