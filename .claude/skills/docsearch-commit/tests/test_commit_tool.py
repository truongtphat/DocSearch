"""Tests for commit_tool.py on temporary git repos with a local bare "origin".

No test touches the real repository or the network. Fake author addresses are built at
runtime so that no address-like literal sits in tracked files.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import commit_tool

NOREPLY = "x" + "@" + "users.noreply.github.com"
OTHER_AUTHOR = "dev" + "@" + "example" + ".com"
GITIGNORE = "docs/plan/progress/\nbuild/out/\n"
PLAN_README = (
    "| # | Milestone | File | Status | Gate |\n"
    "| --- | --- | --- | --- | --- |\n"
    "| M0 | Fake | [M0-fake.md](M0-fake.md) | Not started | gate |\n"
)
ROADMAP = "| Milestone | What | Status |\n| --- | --- | --- |\n| M0 | Fake | Not started |\n"
MILESTONE = (
    "# M0 fake\n\n## Tasks\n\n"
    "- [ ] **M0-T01 · First task**\n  - **Files:** src/a.py\n\n"
    "- [ ] **M0-T02 · Second task**\n  - **Files:** src/b.py\n"
)
PYPROJECT = '[project]\nname = "fake"\nversion = "0.1.0"\n'
INIT = '__version__ = "0.1.0"\n'
ISS = '#define MyAppVersion "0.1.0"\n'
CHANGELOG = "# Changelog\n\n## 2026-12-15 · M0-T01 First task\n\n- Fake entry.\n"
VERSION_FILES = ("pyproject.toml", "src/docsearch/__init__.py", "build/installer.iss")
STATE = (
    "# Execution state\n\n- **Stage:** implementing\n- **Last committed task:** none\n\n"
    "## Recent history (last 5, newest first)\n\n"
)


@dataclass(frozen=True)
class Env:
    repo: Path
    origin: Path


def git(cwd: Path, *args: str, stdin: str | None = None) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        pytest.fail(f"git {args[0]} failed: {proc.stderr}")
    return proc.stdout


def put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def make_env(tmp_path: Path) -> Env:
    origin = tmp_path / "origin.git"
    repo = tmp_path / "work"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "config", "user.name", "Fake Author")
    git(repo, "config", "user.email", NOREPLY)
    git(repo, "config", "commit.gpgsign", "false")
    put(repo / ".gitignore", GITIGNORE)
    put(repo / "CLAUDE.md", "# fake\n")
    put(repo / "docs" / "roadmap.md", ROADMAP)
    put(repo / "docs" / "plan" / "README.md", PLAN_README)
    put(repo / "docs" / "plan" / "M0-fake.md", MILESTONE)
    put(repo / "docs" / "plan" / "STATE.md", STATE)
    put(repo / "src" / "base.py", "BASE = 1\n")
    put(repo / "pyproject.toml", PYPROJECT)
    put(repo / "src" / "docsearch" / "__init__.py", INIT)
    put(repo / "build" / "installer.iss", ISS)
    put(repo / "docs" / "changelog.md", CHANGELOG)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "push", "-q", "origin", "main")
    return Env(repo, origin)


def commit_task(env: Env, task_id: str, files: dict[str, str], *extra: str) -> int:
    """Write files, record them in the task manifest, run `task`; return the exit code."""
    lines = ["# progress", "", "## Files"]
    for rel, text in files.items():
        action = "M" if (env.repo / rel).exists() else "A"
        lines.append(f"{action} {rel}")
        put(env.repo / rel, text)
    put(env.repo / "docs" / "plan" / "progress" / f"{task_id}.md", "\n".join(lines) + "\n")
    return commit_tool.main(["--root", str(env.repo), "task", task_id, *extra])


def head_files(repo: Path) -> set[str]:
    out = git(repo, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "HEAD")
    return {line for line in out.splitlines() if line}


def staged(repo: Path) -> list[str]:
    return [line for line in git(repo, "diff", "--cached", "--name-only").splitlines() if line]


def head_sha(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def origin_ref(env: Env, ref: str) -> str:
    return git(env.origin, "rev-parse", "-q", "--verify", ref).strip()


def origin_tags(env: Env) -> list[str]:
    return [t for t in git(env.origin, "tag", "-l").splitlines() if t]


def run_push(env: Env, *extra: str) -> int:
    return commit_tool.main(["--root", str(env.repo), "push", "M0", *extra])


def test_task_commits_exactly_manifest_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    put(env.repo / "src" / "other.py", "OTHER = 1\n")
    git(env.repo, "add", "src/other.py")
    git(env.repo, "commit", "-q", "-m", "other")
    files = {"src/new.py": "NEW = 1\n", "src/base.py": "BASE = 2\n"}
    assert commit_task(env, "M0-T01", files) == 0
    assert "OK " in capsys.readouterr().out
    assert head_files(env.repo) == {
        "src/new.py",
        "src/base.py",
        "docs/plan/changes/M0.md",
        "docs/plan/STATE.md",
        *VERSION_FILES,
        "docs/changelog.md",
    }
    message = git(env.repo, "log", "-1", "--format=%B")
    assert message.startswith(
        "feat(M0-T01): first task\n\nVersion 0.1.0 → 0.2.0.\n\nCo-Authored-By: Claude"
    )


def test_task_type_and_summary_options(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    put(env.repo / "docs" / "plan" / "progress" / "M0-T01.md", "# p\n\n## Files\nA src/new.py\n")
    put(env.repo / "src" / "new.py", "NEW = 1\n")
    argv = ["--root", str(env.repo), "task", "M0-T01", "--type", "fix", "--summary", "Fix it."]
    assert commit_tool.main(argv) == 0
    assert git(env.repo, "log", "-1", "--format=%s").strip() == "fix(M0-T01): fix it"


def test_task_body_is_the_wrapped_result_line(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    result = "2026-01-02 – " + " ".join(["word"] * 40) + " `src/a_long_path.py`"
    milestone = MILESTONE.replace(
        "  - **Files:** src/a.py\n", f"  - **Files:** src/a.py\n  - **Result:** {result}\n"
    )
    put(env.repo / "docs" / "plan" / "M0-fake.md", milestone)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    message = git(env.repo, "log", "-1", "--format=%B")
    subject, body, version, trailer = message.strip().split("\n\n")
    assert subject == "feat(M0-T01): first task"
    assert body.startswith("word word") and "2026-01-02" not in body
    assert body.endswith("`src/a_long_path.py`")
    assert all(len(line) <= 72 for line in body.splitlines())
    assert version == "Version 0.1.0 → 0.2.0."
    assert trailer.startswith("Co-Authored-By: Claude")


def test_task_result_of_another_task_is_not_used(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    milestone = MILESTONE + "  - **Result:** 2026-01-02 – second task result\n"
    put(env.repo / "docs" / "plan" / "M0-fake.md", milestone)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    assert "second task result" not in git(env.repo, "log", "-1", "--format=%B")


def test_task_rejects_long_subject_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    before = head_sha(env.repo)
    put(env.repo / "docs" / "plan" / "progress" / "M0-T01.md", "# p\n\n## Files\nA src/new.py\n")
    put(env.repo / "src" / "new.py", "NEW = 1\n")
    argv = ["--root", str(env.repo), "task", "M0-T01", "--summary", "x" * 70]
    assert commit_tool.main(argv) == 1
    assert "pass a shorter --summary" in capsys.readouterr().out
    assert head_sha(env.repo) == before
    assert not (env.repo / "docs" / "plan" / "changes" / "M0.md").exists()


def test_task_rejects_unknown_type_exit_1(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    argv = ["--root", str(env.repo), "task", "M0-T01", "--type", "feature"]
    assert commit_tool.main(argv) == 1


@pytest.mark.parametrize(
    ("title", "summary"),
    [
        ("Agent tools", "agent tools"),
        ("CLI = app parity", "CLI = app parity"),
        ("Docs.", "docs"),
        ("x", "x"),
    ],
)
def test_summary_from_title(title: str, summary: str) -> None:
    assert commit_tool.summary_from_title(title) == summary


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        ("feat(M0-T01): first task", True),
        ("chore(M0-T01)!: gate", True),
        ("M0-T01: First task", True),
        ("feat(M0-T011): other", False),
        ("feat: M0-T01 mentioned", False),
        ("docs(plan): M0-T01 brief", False),
    ],
)
def test_is_task_subject(subject: str, expected: bool) -> None:
    assert commit_tool.is_task_subject(subject, "M0-T01") is expected


def test_task_never_stages_unlisted_files(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    put(env.repo / "build" / "out" / "ignored.bin", "not for git\n")
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    files = head_files(env.repo)
    assert "build/out/ignored.bin" not in files
    assert not any(f.startswith("docs/plan/progress/") for f in files)
    assert git(env.repo, "ls-files", "build/out").strip() == ""


def test_task_refuses_unexpected_changes_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    before = head_sha(env.repo)
    put(env.repo / "src" / "stray.py", "STRAY = 1\n")
    put(env.repo / "docs" / "plan" / "progress" / "M0-T01.md", "# p\n\n## Files\nA src/new.py\n")
    put(env.repo / "src" / "new.py", "NEW = 1\n")
    assert commit_tool.main(["--root", str(env.repo), "task", "M0-T01"]) == 1
    out = capsys.readouterr().out
    assert "FAIL unexpected: src/stray.py" in out
    assert head_sha(env.repo) == before
    assert staged(env.repo) == []
    assert not (env.repo / "docs" / "plan" / "changes" / "M0.md").exists()


def test_task_nothing_to_commit_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    put(env.repo / "docs" / "plan" / "progress" / "M0-T01.md", "# p\n\n## Files\nM src/base.py\n")
    before = head_sha(env.repo)
    assert commit_tool.main(["--root", str(env.repo), "task", "M0-T01"]) == 2
    out = capsys.readouterr().out
    assert "WARN listed-but-unchanged: src/base.py" in out
    assert "NOTHING to commit" in out
    assert head_sha(env.repo) == before


def test_task_writes_ledger_and_state(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    ledger = (env.repo / "docs" / "plan" / "changes" / "M0.md").read_text(encoding="utf-8")
    assert ledger.startswith("# M0 change ledger\n\n## M0-T01 · First task (v0.2.0)\n")
    assert "- src/new.py\n" in ledger
    state = (env.repo / "docs" / "plan" / "STATE.md").read_text(encoding="utf-8")
    assert "- **Last committed task:** M0-T01\n" in state
    assert "- **Stage:** implementing\n" in state
    assert not (env.repo / "docs" / "plan" / "progress" / "M0-T01.md").exists()


def test_task_refuses_second_ledger_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    assert commit_task(env, "M0-T01", {"src/more.py": "MORE = 1\n"}) == 1
    assert "already has a ledger entry" in capsys.readouterr().out


def test_task_hook_failure_aborts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    before = head_sha(env.repo)
    hook = env.repo / ".git" / "hooks" / "pre-commit"
    hook.write_bytes(b"#!/bin/sh\necho hygiene-check-failed\nexit 1\n")
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 1
    assert "hygiene-check-failed" in capsys.readouterr().out
    assert head_sha(env.repo) == before
    assert staged(env.repo) == []
    assert not (env.repo / "docs" / "plan" / "changes" / "M0.md").exists()
    state = (env.repo / "docs" / "plan" / "STATE.md").read_text(encoding="utf-8")
    assert "- **Last committed task:** none" in state


def test_task_hook_failure_with_non_utf8_output_is_undone_and_can_be_rerun(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A Windows console hook may print ANSI bytes (0x96 = en dash in cp1252); the tool must not
    # crash, must undo its ledger/STATE edits, and a re-run after the fix must succeed.
    env = make_env(tmp_path)
    before = head_sha(env.repo)
    hook = env.repo / ".git" / "hooks" / "pre-commit"
    hook.write_bytes(b"#!/bin/sh\nprintf 'secret \\226 found\\n'\nexit 1\n")
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 1
    assert "found" in capsys.readouterr().out
    assert head_sha(env.repo) == before
    assert not (env.repo / "docs" / "plan" / "changes" / "M0.md").exists()
    hook.unlink()
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0


def test_push_ok_tags_and_pushes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    assert run_push(env) == 0
    out = capsys.readouterr().out
    assert "PASS fast-forward only" in out
    assert "SUMMARY M0: 2 task(s), 2 commit(s)" in out
    assert "M0-done" in origin_tags(env)
    assert origin_ref(env, "main") == head_sha(env.repo)


def test_push_counts_tasks_pushed_earlier_in_the_milestone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    git(env.repo, "push", "-q", "origin", "main")
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    assert run_push(env) == 0
    assert "PASS ledger complete" in capsys.readouterr().out
    assert "M0-done" in origin_tags(env)


def test_push_behind_remote_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    git(env.repo, "push", "-q", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(env.origin), str(other))
    git(other, "config", "user.name", "Fake Author")
    git(other, "config", "user.email", NOREPLY)
    put(other / "src" / "remote.py", "REMOTE = 1\n")
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", "remote-only")
    git(other, "push", "-q", "origin", "main")
    pushed_before = origin_ref(env, "main")
    assert run_push(env) == 1
    assert "FAIL fast-forward only" in capsys.readouterr().out
    assert origin_ref(env, "main") == pushed_before
    assert "M0-done" not in origin_tags(env)


def test_push_diverged_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(env.origin), str(other))
    git(other, "config", "user.name", "Fake Author")
    git(other, "config", "user.email", NOREPLY)
    put(other / "src" / "remote.py", "REMOTE = 1\n")
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", "remote-only")
    git(other, "push", "-q", "origin", "main")
    remote_before = origin_ref(env, "main")
    assert run_push(env) == 1
    assert "FAIL fast-forward only" in capsys.readouterr().out
    assert origin_ref(env, "main") == remote_before
    assert "M0-done" not in origin_tags(env)


def test_push_never_uses_force(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    calls: list[tuple[str, ...]] = []
    real_run = commit_tool.run_git

    def recording(root: Path, *args: str, stdin: str | None = None) -> Any:
        calls.append(args)
        return real_run(root, *args, stdin=stdin)

    monkeypatch.setattr(commit_tool, "run_git", recording)
    assert run_push(env) == 0
    pushes = [c for c in calls if c and c[0] == "push"]
    assert pushes == [("push", "origin", "main"), ("push", "origin", "M0-done")]
    assert not any("--force" in c or "-f" in c or "--force-with-lease" in c for c in calls)


def test_push_blocks_forbidden_outgoing_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"reports/real/run.log": "row\n"}) == 0
    assert run_push(env) == 1
    out = capsys.readouterr().out
    assert "FAIL no forbidden outgoing files: 1 outgoing file(s)" in out
    assert "M0-done" not in origin_tags(env)


def test_push_blocks_non_noreply_author(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    git(env.repo, "config", "user.email", OTHER_AUTHOR)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    git(env.repo, "config", "user.email", NOREPLY)
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    assert run_push(env) == 1
    out = capsys.readouterr().out
    assert "FAIL no-reply author emails: author domain(s) not no-reply: example.com" in out


def test_push_readme_roadmap_mismatch_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    put(env.repo / "docs" / "roadmap.md", ROADMAP.replace("Not started", "Later"))
    git(env.repo, "add", "docs/roadmap.md")
    git(env.repo, "commit", "-q", "-m", "roadmap drift")
    assert run_push(env) == 1
    assert "FAIL roadmap matches plan: docs/roadmap.md differs" in capsys.readouterr().out


def test_push_existing_tag_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    git(env.repo, "tag", "M0-done")
    assert run_push(env) == 1
    assert "FAIL tag free: tag M0-done already exists" in capsys.readouterr().out
    assert origin_tags(env) == []


def test_push_dry_run_pushes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    remote_before = origin_ref(env, "main")
    assert run_push(env, "--dry-run") == 0
    assert "DRY RUN" in capsys.readouterr().out
    assert origin_ref(env, "main") == remote_before
    assert origin_tags(env) == []
    assert git(env.repo, "tag", "-l", "M0-done").strip() == ""


def test_push_rejects_bad_milestone_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_tool.main(["--root", str(env.repo), "push", "milestone-zero"]) == 1
    assert "milestone must look like M0" in capsys.readouterr().out


def test_push_fetch_failure_exit_3(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    env.origin.rename(tmp_path / "origin-moved.git")
    assert run_push(env) == 3
    assert "FAIL fetch origin" in capsys.readouterr().out


def test_push_main_failure_exit_3_removes_local_tag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/a.py": "A = 1\n"}) == 0
    assert commit_task(env, "M0-T02", {"src/b.py": "B = 1\n"}) == 0
    real_run = commit_tool.run_git

    def refuse_main(root: Path, *args: str, stdin: str | None = None) -> Any:
        if args == ("push", "origin", "main"):
            return subprocess.CompletedProcess(args, 1, "", "denied")
        return real_run(root, *args, stdin=stdin)

    monkeypatch.setattr(commit_tool, "run_git", refuse_main)
    assert run_push(env) == 3
    assert "PUSH FAILED (main)" in capsys.readouterr().out
    assert git(env.repo, "tag", "-l", "M0-done").strip() == ""
    assert origin_tags(env) == []


def test_add_files_records_action_letters(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    put(env.repo / "src" / "new.py", "NEW = 1\n")
    assert (
        commit_tool.main(
            ["--root", str(env.repo), "add-files", "M0-T01", "src/new.py", "src/base.py"]
        )
        == 0
    )
    manifest = (env.repo / "docs" / "plan" / "progress" / "M0-T01.md").read_text(encoding="utf-8")
    assert "A src/new.py" in manifest
    assert "M src/base.py" in manifest
    assert commit_tool.main(["--root", str(env.repo), "add-files", "M0-T01", "../escape.py"]) == 1


def version_at(repo: Path, rel: str, ref: str = "HEAD") -> str:
    return git(repo, "show", f"{ref}:{rel}")


def version_bytes(env: Env) -> dict[str, bytes]:
    names = [*VERSION_FILES, "docs/changelog.md"]
    return {name: (env.repo / name).read_bytes() for name in names}


def test_feat_bumps_minor_in_the_commit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    assert "VERSION 0.1.0 -> 0.2.0" in capsys.readouterr().out
    assert '\nversion = "0.2.0"\n' in version_at(env.repo, "pyproject.toml")
    assert '__version__ = "0.2.0"' in version_at(env.repo, "src/docsearch/__init__.py")
    assert '#define MyAppVersion "0.2.0"' in version_at(env.repo, "build/installer.iss")
    ledger = (env.repo / "docs" / "plan" / "changes" / "M0.md").read_text(encoding="utf-8")
    assert "## M0-T01 · First task (v0.2.0)\n" in ledger
    changelog = (env.repo / "docs" / "changelog.md").read_text(encoding="utf-8")
    assert "## 2026-12-15 · M0-T01 First task · v0.2.0\n" in changelog
    assert "docs/changelog.md" in head_files(env.repo)


def test_fix_bumps_patch(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    argv = ["--type", "fix", "--summary", "fix it"]
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}, *argv) == 0
    assert '__version__ = "0.1.1"' in version_at(env.repo, "src/docsearch/__init__.py")
    assert "Version 0.1.0 → 0.1.1." in git(env.repo, "log", "-1", "--format=%B")


@pytest.mark.parametrize("commit_type", ["docs", "chore"])
def test_other_types_do_not_bump(tmp_path: Path, commit_type: str) -> None:
    env = make_env(tmp_path)
    before = version_bytes(env)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}, "--type", commit_type) == 0
    assert set(VERSION_FILES).isdisjoint(head_files(env.repo))
    assert "docs/changelog.md" not in head_files(env.repo)
    assert version_bytes(env) == before
    assert "Version 0.1.0" not in git(env.repo, "log", "-1", "--format=%B")


def test_bump_none_overrides_feat(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}, "--bump", "none") == 0
    assert set(VERSION_FILES).isdisjoint(head_files(env.repo))
    assert '__version__ = "0.1.0"' in version_at(env.repo, "src/docsearch/__init__.py")


def test_bump_major_overrides_chore(tmp_path: Path) -> None:
    env = make_env(tmp_path)
    args = ["--type", "chore", "--bump", "major"]
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}, *args) == 0
    assert '__version__ = "1.0.0"' in version_at(env.repo, "src/docsearch/__init__.py")
    assert 'version = "1.0.0"' in version_at(env.repo, "pyproject.toml")
    assert "Version 0.1.0 → 1.0.0." in git(env.repo, "log", "-1", "--format=%B")


def test_missing_changelog_heading_warns_and_still_bumps(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    put(env.repo / "docs" / "changelog.md", "# Changelog\n\n## 2026-12-15 · M0-T02 Other\n")
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    assert "WARN changelog heading for M0-T01 not found" in capsys.readouterr().out
    assert '__version__ = "0.2.0"' in version_at(env.repo, "src/docsearch/__init__.py")


def test_failed_commit_restores_version_files_and_changelog(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = make_env(tmp_path)
    before_head = head_sha(env.repo)
    before = version_bytes(env)
    hook = env.repo / ".git" / "hooks" / "pre-commit"
    hook.write_bytes(b"#!/bin/sh\necho hygiene-check-failed\nexit 1\n")
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 1
    assert "hygiene-check-failed" in capsys.readouterr().out
    assert version_bytes(env) == before
    assert head_sha(env.repo) == before_head
    assert staged(env.repo) == []
    assert not (env.repo / "docs" / "plan" / "changes" / "M0.md").exists()
    hook.unlink()
    assert commit_task(env, "M0-T01", {"src/new.py": "NEW = 1\n"}) == 0
    assert '__version__ = "0.2.0"' in version_at(env.repo, "src/docsearch/__init__.py")
