"""Mirror the Claude Code skills, agents and rules for Google Antigravity (D-099).

Sources (edit these): ``.claude/skills/*``, ``.claude/agents/*.md``, ``CLAUDE.md``.
Generated (never edit): ``.agents/skills/*``, ``.agents/agents/*.md``, ``AGENTS.md``.

Harness scripts and their tests are not copied: the copies point at
``py -3 .claude/skills/<name>/scripts/...`` exactly like the originals, so there is
one script and one test per tool. Relative links keep working because the
generated files sit at the same folder depth as their sources.

Exit codes: 0 up to date / written, 1 out of date (check) or unmappable source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

MANIFEST = ".agents/.generated"
SKIP_DIRS = frozenset({"scripts", "tests", "__pycache__"})
SKILL_KEYS = ("name", "description")
MODEL_MAP = {"haiku": "flash", "sonnet": "inherit", "opus": "inherit", "inherit": "inherit"}
# Antigravity tool names from its Claude Code migration table; PowerShell runs commands too.
TOOL_MAP = {
    "Read": ("read_file",),
    "Glob": ("read_file",),
    "Grep": ("read_file",),
    "Edit": ("edit_file",),
    "MultiEdit": ("edit_file",),
    "Write": ("write_file",),
    "Bash": ("run_command", "manage_task"),
    "PowerShell": ("run_command", "manage_task"),
}
AGENT_BODY_REPLACE = (("`.claude/`.", "`.claude/`, `.agents/`, `AGENTS.md`."),)
TOOL_PATH = ".claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py"


class SyncError(Exception):
    """A source file cannot be mapped to Antigravity."""


def marker(source: str) -> str:
    return (
        f"<!-- Generated from {source} by {TOOL_PATH}. "
        "Do not edit: change the source and run the script. -->\n"
    )


def split_frontmatter(text: str, source: str) -> tuple[list[tuple[str, str]], str]:
    """Return (key, value) pairs of a simple ``key: value`` frontmatter, and the body."""
    if not text.startswith("---\n"):
        raise SyncError(f"{source}: no frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise SyncError(f"{source}: unterminated frontmatter")
    pairs: list[tuple[str, str]] = []
    for line in text[4:end].splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            raise SyncError(f"{source}: bad frontmatter line {line!r}")
        pairs.append((key.strip(), value.strip()))
    return pairs, text[end + 5 :]


def join_frontmatter(pairs: list[tuple[str, str]], body: str, source: str) -> str:
    head = "".join(f"{k}: {v}\n" for k, v in pairs)
    return f"---\n{head}---\n\n{marker(source)}{body.lstrip(chr(10))}"


def convert_skill(text: str, source: str) -> str:
    pairs, body = split_frontmatter(text, source)
    return join_frontmatter([(k, v) for k, v in pairs if k in SKILL_KEYS], body, source)


def map_tools(value: str, source: str) -> str:
    out: list[str] = []
    for tool in (t.strip() for t in value.split(",") if t.strip()):
        if tool not in TOOL_MAP:
            raise SyncError(f"{source}: no Antigravity tool for {tool!r}")
        out.extend(t for t in TOOL_MAP[tool] if t not in out)
    return "[" + ", ".join(out) + "]"


def convert_agent(text: str, source: str) -> str:
    pairs, body = split_frontmatter(text, source)
    mapped: list[tuple[str, str]] = []
    for key, value in pairs:
        if key == "model":
            if value not in MODEL_MAP:
                raise SyncError(f"{source}: no Antigravity model for {value!r}")
            mapped.append((key, MODEL_MAP[value]))
        elif key == "tools":
            mapped.append((key, map_tools(value, source)))
        else:
            mapped.append((key, value))
    for old, new in AGENT_BODY_REPLACE:
        body = body.replace(old, new)
    return join_frontmatter(mapped, body, source)


def convert_rules(text: str) -> str:
    return (
        marker("CLAUDE.md") + "\n# Antigravity notes\n\n"
        "These are the project rules from `CLAUDE.md`, mirrored for Antigravity. "
        "Read them with this mapping:\n\n"
        "- Skills named below live in `.agents/skills/` (copies); their harness "
        "scripts stay in `.claude/skills/<name>/scripts/`, run exactly as written.\n"
        "- The orchestrator (Sonnet in the text) is the main agent; the Haiku "
        "implementer is the subagent `docsearch-implementer` (`.agents/agents/`).\n"
        "- Never edit `.agents/` or this file: edit `.claude/` or `CLAUDE.md`, then run "
        f"`py -3 {TOOL_PATH}`.\n\n---\n\n" + text
    )


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def build(root: Path) -> dict[str, bytes]:
    """Map each generated repo-relative path to its content."""
    out: dict[str, bytes] = {}
    skills = root / ".claude" / "skills"
    for skill in sorted(p for p in skills.iterdir() if p.is_dir()):
        for path in sorted(skill.rglob("*")):
            rel = path.relative_to(skill)
            if not path.is_file() or SKIP_DIRS.intersection(rel.parts):
                continue
            src = path.relative_to(root).as_posix()
            dest = f".agents/skills/{skill.name}/{rel.as_posix()}"
            if rel.as_posix() == "SKILL.md":
                out[dest] = convert_skill(read_text(path), src).encode("utf-8")
            else:
                out[dest] = path.read_bytes()
    agents = root / ".claude" / "agents"
    for path in sorted(agents.glob("*.md")) if agents.is_dir() else []:
        src = path.relative_to(root).as_posix()
        out[f".agents/agents/{path.name}"] = convert_agent(read_text(path), src).encode("utf-8")
    out["AGENTS.md"] = convert_rules(read_text(root / "CLAUDE.md")).encode("utf-8")
    out[MANIFEST] = ("\n".join(sorted(out)) + "\n").encode("utf-8")
    return out


def old_manifest(root: Path) -> list[str]:
    path = root / MANIFEST
    return read_text(path).split() if path.is_file() else []


def diff(root: Path, wanted: dict[str, bytes]) -> tuple[list[str], list[str]]:
    """Return (paths to write, stale paths to delete)."""
    changed = [
        p
        for p, data in wanted.items()
        if not (root / p).is_file() or (root / p).read_bytes() != data
    ]
    stale = [p for p in old_manifest(root) if p not in wanted and (root / p).is_file()]
    return changed, stale


def apply(root: Path, wanted: dict[str, bytes], changed: list[str], stale: list[str]) -> None:
    for rel in changed:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wanted[rel])
    for rel in stale:
        path = root / rel
        path.unlink()
        parent = path.parent
        while parent != root and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", default="write", choices=("write", "check"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[4])
    args = parser.parse_args(argv)
    root: Path = args.root
    try:
        wanted = build(root)
    except SyncError as exc:
        print(f"FAIL {exc}")
        return 1
    changed, stale = diff(root, wanted)
    if args.command == "check":
        for rel in changed:
            print(f"FAIL out of date: {rel}")
        for rel in stale:
            print(f"FAIL stale: {rel}")
        if changed or stale:
            print(f"Run: py -3 {TOOL_PATH}")
            return 1
        print(f"OK antigravity mirror up to date ({len(wanted)} files)")
        return 0
    apply(root, wanted, changed, stale)
    print(f"OK wrote {len(changed)}, removed {len(stale)}, {len(wanted)} files in mirror")
    return 0


if __name__ == "__main__":
    sys.exit(main())
