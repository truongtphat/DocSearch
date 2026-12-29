"""Tests for skill_lint.py: one fixture per violation type, plus the real repo."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import skill_lint

GOOD_SKILL = "---\nname: {name}\ndescription: Demo skill for tests.\n---\n\n# Demo\n"
GOOD_AGENT = "---\nname: demo-agent\ndescription: Demo agent.\nmodel: haiku\n---\n\nBody.\n"
GOOD_SCRIPT = '"""Demo tool."""\n\nimport json\nimport re\n\nprint(json.dumps(re.escape("x")))\n'
GOOD_TEST = "def test_placeholder() -> None:\n    assert 1 == 1\n"


def put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def make_skill(root: Path, name: str = "docsearch-demo") -> Path:
    skill = root / ".claude" / "skills" / name
    put(skill / "SKILL.md", GOOD_SKILL.format(name=name))
    put(skill / "scripts" / "demo_tool.py", GOOD_SCRIPT)
    put(skill / "tests" / "test_demo_tool.py", GOOD_TEST)
    return skill


def make_root(tmp_path: Path) -> Path:
    root = tmp_path
    put(root / "CLAUDE.md", "| Skill | Use |\n| --- | --- |\n| `docsearch-demo` | demo |\n")
    make_skill(root)
    put(root / ".claude" / "agents" / "demo-agent.md", GOOD_AGENT)
    return root


def lint_text(root: Path) -> str:
    problems, _, _ = skill_lint.lint(root)
    return "\n".join(problems)


def test_clean_fixture_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    assert skill_lint.lint(root)[0] == []
    assert skill_lint.main(["--root", str(root)]) == 0
    assert "skill lint OK: 1 skills, 1 scripts" in capsys.readouterr().out


def test_frontmatter_name_must_equal_folder(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/skills/docsearch-demo/SKILL.md", GOOD_SKILL.format(name="other"))
    assert "frontmatter name must equal folder 'docsearch-demo'" in lint_text(root)


def test_missing_description_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/skills/docsearch-demo/SKILL.md", "---\nname: docsearch-demo\n---\n")
    assert "frontmatter description missing" in lint_text(root)


def test_missing_skill_md_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    (root / ".claude/skills/docsearch-demo/SKILL.md").unlink()
    assert "SKILL.md missing" in lint_text(root)


def test_broken_relative_link_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    body = GOOD_SKILL.format(name="docsearch-demo") + "\nSee [gone](references/missing.md).\n"
    put(root / ".claude/skills/docsearch-demo/SKILL.md", body)
    assert "broken link references/missing.md" in lint_text(root)


def test_script_without_test_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/skills/docsearch-demo/scripts/extra_tool.py", GOOD_SCRIPT)
    assert "no test .claude/skills/docsearch-demo/tests/test_extra_tool.py" in lint_text(root)


def test_network_import_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(
        root / ".claude/skills/docsearch-demo/scripts/demo_tool.py",
        "import urllib.request\n\nprint(urllib.request)\n",
    )
    assert "network module import 'urllib.request'" in lint_text(root)


def test_non_stdlib_import_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/skills/docsearch-demo/scripts/demo_tool.py", "import typer\n")
    assert "non-stdlib import 'typer'" in lint_text(root)


def test_import_of_a_script_of_the_same_folder_is_allowed(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    scripts = root / ".claude/skills/docsearch-demo/scripts"
    put(scripts / "demo_tool.py", "import demo_part\nimport other_part\n")
    put(scripts / "demo_part.py", "import json\n")
    text = lint_text(root)
    assert "non-stdlib import 'demo_part'" not in text
    assert "non-stdlib import 'other_part'" in text


def test_project_import_allowed_when_skill_says_requires_venv(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    skill = root / ".claude/skills/docsearch-demo"
    put(skill / "SKILL.md", GOOD_SKILL.format(name="docsearch-demo") + "\nRequires venv.\n")
    put(skill / "scripts/demo_tool.py", "import typer\n")
    assert "non-stdlib import 'typer'" not in lint_text(root)


def test_network_import_still_reported_when_skill_says_requires_venv(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    skill = root / ".claude/skills/docsearch-demo"
    put(skill / "SKILL.md", GOOD_SKILL.format(name="docsearch-demo") + "\nRequires venv.\n")
    put(skill / "scripts/demo_tool.py", "import socket\n")
    assert "network module import 'socket'" in lint_text(root)


def test_duplicate_script_name_across_skills(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    make_skill(root, "docsearch-other")
    put(root / "CLAUDE.md", "`docsearch-demo` and `docsearch-other`\n")
    text = lint_text(root)
    assert "script demo_tool.py is not unique" in text
    assert "test test_demo_tool.py is not unique" in text


def test_skill_not_listed_in_claude_md(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / "CLAUDE.md", "nothing listed here\n")
    assert "not listed in the CLAUDE.md skills table" in lint_text(root)


def test_agent_missing_model_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/agents/demo-agent.md", "---\nname: demo\ndescription: x\n---\n")
    assert "frontmatter 'model' missing" in lint_text(root)


def test_main_exit_1_on_violation(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    put(root / ".claude/skills/docsearch-demo/SKILL.md", "no frontmatter here\n")
    assert skill_lint.main(["--root", str(root)]) == 1
    assert "VIOLATION" in capsys.readouterr().out


def test_real_repo_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert skill_lint.main(["--root", str(skill_lint.default_root())]) == 0
    assert "skill lint OK" in capsys.readouterr().out


def test_long_description_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    md = root / ".claude" / "skills" / "docsearch-demo" / "SKILL.md"
    put(md, "---\nname: docsearch-demo\ndescription: " + "x" * 301 + "\n---\n")
    assert "description 301 chars (max 300)" in lint_text(root)


def test_oversized_skill_md_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    md = root / ".claude" / "skills" / "docsearch-demo" / "SKILL.md"
    put(md, GOOD_SKILL.format(name="docsearch-demo") + "y" * skill_lint.SKILL_MD_MAX_BYTES)
    assert "move detail to references/" in lint_text(root)


def test_oversized_agent_is_reported(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    put(root / ".claude" / "agents" / "demo-agent.md", GOOD_AGENT + "z" * 7000)
    assert "demo-agent.md: " in lint_text(root)
    assert "(max 6144)" in lint_text(root)
