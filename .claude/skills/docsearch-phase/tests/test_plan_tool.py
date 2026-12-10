"""Tests for plan_tool.py: next, status, mark and lint on fictional plan trees."""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plan_tool

PLAN_TABLE_HEAD = "| # | Milestone | File | Status | Gate |\n| --- | --- | --- | --- | --- |\n"


def task_block(
    task_id: str,
    title: str,
    *,
    deps: str = "–",
    done: bool = False,
    marker: str = "",
    result: str = "_–_",
) -> str:
    box = "x" if done else " "
    lines = [
        f"- [{box}] **{task_id} · {title}**{marker}",
        "  - **Files:** `src/x.py`",
        f"  - **Depends on:** {deps}",
        "  - **Do:**",
        "    - something useful",
        "  - **Done when:** a checkable outcome",
        f"  - **Result:** {result}",
        "",
    ]
    return "\n".join(lines) + "\n"


def put(path: Path, text: str) -> None:
    """Write UTF-8 bytes so that the test controls every line ending."""
    path.write_bytes(text.encode("utf-8"))


def write_repo(
    root: Path,
    milestone_files: dict[str, str],
    *,
    status: str = "Not started",
    briefs: tuple[str, ...] = (),
) -> None:
    """Create README table + milestone files + briefs for milestone M0."""
    plan = root / "docs" / "plan"
    plan.mkdir(parents=True)
    put(root / "CLAUDE.md", "# fake\n")
    rows = f"| M0 | Fake | [M0-fake.md](M0-fake.md) | {status} | gate |\n"
    put(plan / "README.md", PLAN_TABLE_HEAD + rows)
    for name, body in milestone_files.items():
        put(plan / name, body)
    for task_id in briefs:
        brief_dir = plan / "briefs" / "M0"
        brief_dir.mkdir(parents=True, exist_ok=True)
        put(brief_dir / f"{task_id}.md", "# brief\n")


def milestone_text(*blocks: str) -> str:
    return "# M0 fake\n\n> intro line\n\n## Tasks\n\n" + "\n".join(blocks)


def run(root: Path, *args: str) -> int:
    return plan_tool.main(["--root", str(root), *args])


def test_next_picks_in_progress_first(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Open first"),
        task_block("M0-T02", "Started", marker=" _(in progress)_"),
    )
    write_repo(tmp_path, {"M0-fake.md": body}, briefs=("M0-T02",))
    assert run(tmp_path, "next") == 0
    out = capsys.readouterr().out
    assert out.startswith("M0-T02 | Started | docs/plan/briefs/M0/M0-T02.md | yes")


def test_next_respects_dependencies(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Needs second", deps="M0-T02"),
        task_block("M0-T02", "Base"),
    )
    write_repo(tmp_path, {"M0-fake.md": body})
    assert run(tmp_path, "next") == 0
    assert capsys.readouterr().out.startswith("M0-T02 |")
    body_done = milestone_text(
        task_block("M0-T01", "Needs second", deps="M0-T02"),
        task_block("M0-T02", "Base", done=True),
    )
    put(tmp_path / "docs" / "plan" / "M0-fake.md", body_done)
    assert run(tmp_path, "next") == 0
    assert capsys.readouterr().out.startswith("M0-T01 |")


def test_next_gate_last(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Gate: whole milestone", deps="–"),
        task_block("M0-T02", "Ordinary work"),
    )
    write_repo(tmp_path, {"M0-fake.md": body})
    assert run(tmp_path, "next") == 0
    assert capsys.readouterr().out.startswith("M0-T02 |")


def test_next_none_runnable_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Waiting", marker=" _(blocked: needs samples)_"),
        task_block("M0-T02", "Owner step", deps="owner runs survey"),
    )
    write_repo(tmp_path, {"M0-fake.md": body})
    assert run(tmp_path, "next") == 2
    out = capsys.readouterr().out
    assert "NONE runnable" in out
    assert "blocked: needs samples" in out
    assert "waits on owner" in out


def test_mark_done_preserves_other_bytes(tmp_path: Path) -> None:
    text = "# M0 fake\n\nUnrelated Vietnamese text: tiếng Việt, ký tự.\n\n## Tasks\n\n"
    text += task_block("M0-T01", "First") + "\n" + task_block("M0-T02", "Second")
    write_repo(tmp_path, {"M0-fake.md": text})
    path = tmp_path / "docs" / "plan" / "M0-fake.md"
    before = path.read_bytes().decode("utf-8").split("\n")
    assert run(tmp_path, "mark", "M0-T01", "--done", "built the thing") == 0
    after = path.read_bytes().decode("utf-8").split("\n")
    assert len(before) == len(after)
    changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
    assert [before[i] for i in changed] == [
        "- [ ] **M0-T01 · First**",
        "  - **Result:** _–_",
    ]
    today = dt.date.today().isoformat()
    assert after[changed[0]] == "- [x] **M0-T01 · First**"
    assert after[changed[1]] == f"  - **Result:** {today} – built the thing"


def test_mark_blocked_and_open_roundtrip(tmp_path: Path) -> None:
    original = milestone_text(task_block("M0-T01", "Round trip"))
    write_repo(tmp_path, {"M0-fake.md": original})
    path = tmp_path / "docs" / "plan" / "M0-fake.md"
    assert run(tmp_path, "mark", "M0-T01", "--blocked", "needs samples") == 0
    assert "- [ ] **M0-T01 · Round trip** _(blocked: needs samples)_" in path.read_text(
        encoding="utf-8"
    )
    assert run(tmp_path, "mark", "M0-T01", "--open") == 0
    assert path.read_bytes().decode("utf-8") == original


def test_mark_unknown_id_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_repo(tmp_path, {"M0-fake.md": milestone_text(task_block("M0-T01", "Only"))})
    assert run(tmp_path, "mark", "M0-T99", "--in-progress") == 1
    assert "unknown task M0-T99" in capsys.readouterr().out


def test_mark_keeps_crlf_line_endings(tmp_path: Path) -> None:
    text = milestone_text(task_block("M0-T01", "Crlf"), task_block("M0-T02", "Other"))
    write_repo(tmp_path, {"M0-fake.md": text.replace("\n", "\r\n")})
    path = tmp_path / "docs" / "plan" / "M0-fake.md"
    assert run(tmp_path, "mark", "M0-T01", "--in-progress") == 0
    raw = path.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n") == text.count("\n")
    assert b"- [ ] **M0-T01 \xc2\xb7 Crlf** _(in progress)_\r\n" in raw


def test_lint_detects_duplicate_unknown_cyclic_missing_brief(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    body = milestone_text(
        task_block("M0-T01", "Loop A", deps="M0-T02"),
        task_block("M0-T02", "Loop B", deps="M0-T01", marker=" _(in progress)_"),
        task_block("M0-T03", "Unknown dep", deps="M0-T42"),
        task_block("M0-T03", "Duplicate ID"),
        task_block("M0-T04", "Open, briefed later"),
    )
    write_repo(tmp_path, {"M0-fake.md": body}, briefs=("M0-T01",))
    assert run(tmp_path, "lint") == 1
    out = capsys.readouterr().out
    assert "duplicate task ID M0-T03" in out
    assert "unknown dependency M0-T42" in out
    assert "cyclic dependency" in out
    assert "M0-T02: missing brief docs/plan/briefs/M0/M0-T02.md" in out
    assert "M0-T01: missing brief" not in out
    assert "M0-T04: missing brief" not in out  # open tasks may be briefed just in time


def test_lint_missing_required_field_is_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    body = task_block("M0-T01", "Missing do").replace("  - **Do:**\n    - something useful\n", "")
    write_repo(tmp_path, {"M0-fake.md": milestone_text(body)}, briefs=("M0-T01",))
    assert run(tmp_path, "lint") == 1
    assert "M0-T01: missing field 'Do'" in capsys.readouterr().out


def test_lint_passes_on_clean_plan(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Clean"), task_block("M0-T02", "Also", deps="M0-T01")
    )
    write_repo(tmp_path, {"M0-fake.md": body}, briefs=("M0-T01", "M0-T02"))
    assert run(tmp_path, "lint") == 0
    assert "lint OK: 2 tasks in 1 milestones" in capsys.readouterr().out


def test_status_counts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = milestone_text(
        task_block("M0-T01", "Done one", done=True),
        task_block("M0-T02", "Started", marker=" _(in progress)_"),
        task_block("M0-T03", "Stuck", marker=" _(blocked: wait)_"),
        task_block("M0-T04", "Open"),
    )
    write_repo(tmp_path, {"M0-fake.md": body})
    assert run(tmp_path, "status") == 0
    assert capsys.readouterr().out.strip() == ("M0 | open 1 | in progress 1 | blocked 1 | done 1")


def test_real_repo_lint_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert plan_tool.main(["--root", str(plan_tool.default_root()), "lint"]) == 0
    assert "lint OK" in capsys.readouterr().out


def test_lint_allows_milestone_without_briefs_dir(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A milestone whose briefing has not started (no briefs folder) is not an error."""
    body = milestone_text(task_block("M0-T01", "First"))
    write_repo(tmp_path, {"M0-fake.md": body})
    assert run(tmp_path, "lint") == 0
    assert "missing brief" not in capsys.readouterr().out
