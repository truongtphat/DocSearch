"""Tests for antigravity_sync.py: conversion, write/check modes, stale cleanup, real repo."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import antigravity_sync as sync

SKILL = (
    "---\nname: docsearch-demo\ndescription: Demo skill.\nmodel: sonnet\n---\n\n"
    "# Demo\nSee [x](../../../CLAUDE.md).\n"
)
AGENT = (
    "---\nname: demo-agent\ndescription: Demo agent.\nmodel: haiku\n"
    "tools: Read, Write, Edit, Glob, Grep, Bash, PowerShell\n---\n\n"
    "Never edit: `requirements/`, `.claude/`. The orchestrator owns those.\n"
)


def put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def make_root(tmp_path: Path) -> Path:
    put(tmp_path / "CLAUDE.md", "# Rules\n")
    skill = tmp_path / ".claude" / "skills" / "docsearch-demo"
    put(skill / "SKILL.md", SKILL)
    put(skill / "references" / "more.md", "More.\n")
    put(skill / "scripts" / "demo_tool.py", "print(1)\n")
    put(skill / "tests" / "test_demo_tool.py", "def test_x() -> None:\n    assert 1\n")
    put(tmp_path / ".claude" / "agents" / "demo-agent.md", AGENT)
    return tmp_path


def run(root: Path, *args: str) -> int:
    return sync.main([*args, "--root", str(root)])


def test_write_creates_mirror_without_scripts(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    assert run(root) == 0
    skill = root / ".agents" / "skills" / "docsearch-demo"
    assert (skill / "references" / "more.md").read_text(encoding="utf-8") == "More.\n"
    assert not (skill / "scripts").exists()
    assert not (skill / "tests").exists()
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith(
        "---\nname: docsearch-demo\ndescription: Demo skill.\n---\n\n<!-- Generated"
    )
    assert "model:" not in text
    assert text.endswith("# Demo\nSee [x](../../../CLAUDE.md).\n")


def test_agent_model_tools_and_body_are_mapped(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    run(root)
    text = (root / ".agents" / "agents" / "demo-agent.md").read_text(encoding="utf-8")
    assert "model: flash\n" in text
    assert "tools: [read_file, write_file, edit_file, run_command, manage_task]\n" in text
    assert "`.claude/`, `.agents/`, `AGENTS.md`." in text


def test_rules_mirror_keeps_claude_md(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    run(root)
    text = (root / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith("<!-- Generated from CLAUDE.md")
    assert text.endswith("---\n\n# Rules\n")


def test_check_passes_after_write_and_fails_on_drift(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_root(tmp_path)
    assert run(root, "check") == 1
    run(root)
    assert run(root, "check") == 0
    put(root / ".claude" / "skills" / "docsearch-demo" / "references" / "more.md", "Changed.\n")
    capsys.readouterr()
    assert run(root, "check") == 1
    assert (
        "out of date: .agents/skills/docsearch-demo/references/more.md" in capsys.readouterr().out
    )


def test_removed_source_is_deleted_but_foreign_files_kept(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    run(root)
    own = root / ".agents" / "skills" / "my-own" / "SKILL.md"
    put(own, "---\ndescription: mine\n---\n")
    (root / ".claude" / "skills" / "docsearch-demo" / "references" / "more.md").unlink()
    assert run(root, "check") == 1
    assert run(root) == 0
    assert not (root / ".agents" / "skills" / "docsearch-demo" / "references").exists()
    assert own.is_file()
    assert run(root, "check") == 0


def test_unknown_tool_or_model_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    put(root / ".claude" / "agents" / "demo-agent.md", AGENT.replace("PowerShell", "Telepathy"))
    assert run(root) == 1
    assert "Telepathy" in capsys.readouterr().out
    put(root / ".claude" / "agents" / "demo-agent.md", AGENT.replace("haiku", "gpt"))
    assert run(root) == 1
    assert not (root / ".agents").exists()


def test_missing_frontmatter_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude" / "skills" / "docsearch-demo" / "SKILL.md", "# no frontmatter\n")
    assert run(root) == 1


def test_real_repo_mirror_is_current() -> None:
    assert sync.main(["check"]) == 0
