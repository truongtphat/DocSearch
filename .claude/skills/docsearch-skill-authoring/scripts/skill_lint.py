"""Skill lint: checks every project skill, its harness scripts and tests, and the agents.

Stdlib only, offline. Used by check.ps1 and the docsearch-skill-authoring skill.
Exit codes: 0 ok, 1 one or more violations (one line each).
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

NETWORK_MODULES = frozenset(
    {
        "socket",
        "requests",
        "urllib",
        "http",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "ssl",
        "xmlrpc",
        "websocket",
        "websockets",
    }
)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
KEY_RE = re.compile(r"^([A-Za-z_-]+):\s*(.*)$")
AGENT_KEYS = ("name", "description", "model")
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "#")
# Token budgets (D-090). Descriptions are loaded in every session; SKILL.md and agent files on
# every use. Long material belongs in references/, which is read only when a step needs it.
DESCRIPTION_MAX_CHARS = 300
SKILL_MD_MAX_BYTES = 6144
AGENT_MD_MAX_BYTES = 6144


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "CLAUDE.md").is_file():
            return candidate
    return Path.cwd()


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


# A SKILL.md containing this phrase (any case) may import project packages: its scripts run with
# the project venv instead of the bare interpreter (see docsearch-skill-authoring).
VENV_MARKER = "requires venv"


def frontmatter(text: str) -> dict[str, str] | None:
    """Simple `key: value` pairs between two --- lines; None when missing or unterminated."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    values: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return values
        match = KEY_RE.match(line.rstrip("\r"))
        if match is not None:
            values[match.group(1)] = match.group(2).strip()
    return None


def skill_dirs(root: Path) -> list[Path]:
    base = root / ".claude" / "skills"
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir() if p.is_dir())


def check_skill_md(skill: Path, root: Path) -> list[str]:
    md = skill / "SKILL.md"
    if not md.is_file():
        return [f"{rel(skill, root)}: SKILL.md missing"]
    fm = frontmatter(read_text(md))
    if fm is None:
        return [f"{rel(md, root)}: frontmatter missing or not closed"]
    problems: list[str] = []
    if fm.get("name") != skill.name:
        problems.append(f"{rel(md, root)}: frontmatter name must equal folder '{skill.name}'")
    if not fm.get("description"):
        problems.append(f"{rel(md, root)}: frontmatter description missing")
    problems.extend(budget_problems(md, fm, root, SKILL_MD_MAX_BYTES))
    return problems


def budget_problems(md: Path, fm: dict[str, str], root: Path, max_bytes: int) -> list[str]:
    """Token budget: description length and file size."""
    problems: list[str] = []
    description = fm.get("description", "")
    if len(description) > DESCRIPTION_MAX_CHARS:
        problems.append(
            f"{rel(md, root)}: description {len(description)} chars (max {DESCRIPTION_MAX_CHARS})"
        )
    size = md.stat().st_size
    if size > max_bytes:
        problems.append(
            f"{rel(md, root)}: {size} bytes (max {max_bytes}); move detail to references/"
        )
    return problems


def check_links(skill: Path, root: Path) -> list[str]:
    problems: list[str] = []
    for md in sorted(skill.rglob("*.md")):
        for target in LINK_RE.findall(read_text(md)):
            if target.startswith(EXTERNAL_PREFIXES):
                continue
            path_part = target.split("#", maxsplit=1)[0]
            if path_part and not (md.parent / path_part).exists():
                problems.append(f"{rel(md, root)}: broken link {path_part}")
    return problems


def import_problems(script: Path, root: Path, needs_venv: bool = False) -> list[str]:
    """Network imports are never allowed. Other third-party imports need ``needs_venv``; a script
    may import another script of its own folder."""
    tree = ast.parse(read_text(script), filename=str(script))
    siblings = {path.stem for path in script.parent.glob("*.py")}
    problems: list[str] = []
    for node in ast.walk(tree):
        for module in _imported_modules(node):
            top = module.split(".", maxsplit=1)[0]
            if top in NETWORK_MODULES:
                problems.append(f"{rel(script, root)}: network module import '{module}'")
            elif top not in sys.stdlib_module_names | siblings and not needs_venv:
                problems.append(f"{rel(script, root)}: non-stdlib import '{module}'")
    return problems


def _imported_modules(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        return [node.module]
    return []


def scripts_of(skill: Path) -> list[Path]:
    return sorted((skill / "scripts").glob("*.py")) if (skill / "scripts").is_dir() else []


def check_scripts(skill: Path, root: Path) -> list[str]:
    problems: list[str] = []
    skill_md = skill / "SKILL.md"
    needs_venv = skill_md.is_file() and VENV_MARKER in read_text(skill_md).lower()
    for script in scripts_of(skill):
        test = skill / "tests" / f"test_{script.stem}.py"
        if not test.is_file():
            problems.append(f"{rel(script, root)}: no test {rel(test, root)}")
        problems.extend(import_problems(script, root, needs_venv=needs_venv))
    return problems


def check_registered(skill: Path, root: Path) -> list[str]:
    claude_md = root / "CLAUDE.md"
    if not claude_md.is_file():
        return [f"{rel(claude_md, root)} missing"]
    if f"`{skill.name}`" not in read_text(claude_md):
        return [f"{rel(skill, root)}: not listed in the CLAUDE.md skills table"]
    return []


def unique_name_problems(skills: list[Path], root: Path) -> list[str]:
    owners: dict[str, list[str]] = defaultdict(list)
    for skill in skills:
        for script in scripts_of(skill):
            owners[f"script {script.name}"].append(rel(script, root))
            owners[f"test test_{script.stem}.py"].append(
                rel(skill / "tests" / f"test_{script.stem}.py", root)
            )
    return [
        f"{name} is not unique: {', '.join(paths)}"
        for name, paths in sorted(owners.items())
        if len(paths) > 1
    ]


def check_agents(root: Path) -> list[str]:
    problems: list[str] = []
    base = root / ".claude" / "agents"
    for agent in sorted(base.glob("*.md")) if base.is_dir() else []:
        fm = frontmatter(read_text(agent))
        if fm is None:
            problems.append(f"{rel(agent, root)}: frontmatter missing or not closed")
            continue
        for key in AGENT_KEYS:
            if not fm.get(key):
                problems.append(f"{rel(agent, root)}: frontmatter '{key}' missing")
        problems.extend(budget_problems(agent, fm, root, AGENT_MD_MAX_BYTES))
    return problems


def lint(root: Path) -> tuple[list[str], int, int]:
    """Return (violations, skill count, script count)."""
    skills = skill_dirs(root)
    problems: list[str] = []
    for skill in skills:
        problems.extend(check_skill_md(skill, root))
        problems.extend(check_links(skill, root))
        problems.extend(check_scripts(skill, root))
        problems.extend(check_registered(skill, root))
    problems.extend(unique_name_problems(skills, root))
    problems.extend(check_agents(root))
    script_count = sum(len(scripts_of(s)) for s in skills)
    return problems, len(skills), script_count


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="skill_lint", description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root(), help="repo root")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 1
    problems, skill_count, script_count = lint(args.root)
    for problem in problems:
        print(f"VIOLATION {problem}")
    if problems:
        return 1
    print(f"skill lint OK: {skill_count} skills, {script_count} scripts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
