"""Tests for state_tool.py on a fictional STATE.md."""

from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import state_tool

STATE_TEXT = "\n".join(
    [
        "# Execution state",
        "",
        "> Fictional state file for tests.",
        "",
        "- **Updated:** 2026-01-01",
        "- **Milestone:** M0 – Fictional milestone",
        "- **Current task:** M0-T13 (round 0)",
        "- **Stage:** implementing",
        "  <!-- one of: briefing | ready | implementing -->",
        "- **Last committed task:** M0-T12",
        "- **Next action:** review the task",
        "",
        "## Recent history (last 5, newest first)",
        "",
        "- 2026-01-05 – entry five",
        "- 2026-01-04 – entry four",
        "- 2026-01-03 – entry three",
        "- 2026-01-02 – entry two",
        "- 2026-01-01 – entry one",
        "",
    ]
)


def make_root(tmp_path: Path, text: str = STATE_TEXT) -> Path:
    plan = tmp_path / "docs" / "plan"
    plan.mkdir(parents=True)
    (tmp_path / "CLAUDE.md").write_bytes(b"# fake\n")
    (plan / "STATE.md").write_bytes(text.encode("utf-8"))
    return tmp_path


def read_state(root: Path) -> list[str]:
    return (root / "docs" / "plan" / "STATE.md").read_bytes().decode("utf-8").split("\n")


def run(root: Path, *args: str) -> int:
    return state_tool.main(["--root", str(root), *args])


def test_set_validates_stage(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    before = read_state(root)
    assert run(root, "set", "Stage=bogus") == 1
    assert "invalid Stage 'bogus'" in capsys.readouterr().out
    assert read_state(root) == before
    assert run(root, "set", "Stage=gate") == 0
    assert "- **Stage:** gate" in read_state(root)


def test_set_refreshes_updated(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    assert run(root, "set", "Current task=M0-T02 (round 1)") == 0
    today = dt.date.today().isoformat()
    lines = read_state(root)
    assert f"- **Updated:** {today}" in lines
    assert "- **Current task:** M0-T02 (round 1)" in lines


def test_set_refuses_explicit_updated(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    before = read_state(root)
    assert run(root, "set", "Updated=2000-01-01") == 1
    assert read_state(root) == before


def test_history_keeps_last_five_newest_first(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    assert run(root, "history", "entry six") == 0
    lines = read_state(root)
    head = lines.index("## Recent history (last 5, newest first)")
    bullets = [line for line in lines[head + 1 :] if line.startswith("- ")]
    today = dt.date.today().isoformat()
    assert len(bullets) == 5
    assert bullets[0] == f"- {today} – entry six"
    assert bullets[1] == "- 2026-01-05 – entry five"
    assert "- 2026-01-01 – entry one" not in lines


def test_history_without_section_exit_1(tmp_path: Path) -> None:
    root = make_root(tmp_path, "# nothing here\n")
    assert run(root, "history", "anything") == 1


def test_unknown_key_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    before = read_state(root)
    assert run(root, "get", "Nope") == 1
    assert run(root, "set", "Nope=1") == 1
    assert "unknown key 'Nope'" in capsys.readouterr().out
    assert read_state(root) == before


def test_other_lines_unchanged(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    before = read_state(root)
    assert run(root, "set", "Stage=reviewing", "Next action=wait for review") == 0
    after = read_state(root)
    assert len(before) == len(after)
    changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
    assert [before[i] for i in changed] == [
        "- **Updated:** 2026-01-01",
        "- **Stage:** implementing",
        "- **Next action:** review the task",
    ]
    assert after[changed[1]] == "- **Stage:** reviewing"
    assert after[changed[2]] == "- **Next action:** wait for review"
    assert "  <!-- one of: briefing | ready | implementing -->" in after


def test_get_prints_value(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    assert run(root, "get", "Stage") == 0
    assert capsys.readouterr().out == "implementing\n"


def test_show_prints_file_unchanged(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    assert run(root, "show") == 0
    assert capsys.readouterr().out == STATE_TEXT


def test_missing_state_file_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "CLAUDE.md").write_bytes(b"# fake\n")
    assert run(tmp_path, "show") == 1
    assert "STATE.md not found" in capsys.readouterr().out


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "state_tool.py"


def test_get_prints_utf8_on_a_cp1252_console(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    env.pop("PYTHONUTF8", None)
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "get", "Milestone"],
        capture_output=True,
        env=env,
        check=False,
    )
    assert done.returncode == 0
    assert done.stdout.decode("utf-8").strip() == "M0 – Fictional milestone"


@pytest.mark.parametrize("args", [("set", "Next action=a \x96 b"), ("history", "a \x96 b")])
def test_control_characters_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], args: tuple[str, str]
) -> None:
    root = make_root(tmp_path)
    before = read_state(root)
    assert run(root, *args) == 1
    assert "control character" in capsys.readouterr().out
    assert read_state(root) == before
