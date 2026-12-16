"""Commit harness: check, add-files, task and push, driven by recorded file manifests.

Exact behaviour and exit codes are specified in .claude/skills/docsearch-commit/SKILL.md.
Stdlib only. Exit codes: 0 ok, 1 check failed or invalid input, 2 nothing to commit,
3 push failed (network or auth; everything stays committed).
Never stages with `git add -A`, never pushes with --force, never bypasses hooks.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import ModuleType


def _load_version_tool() -> ModuleType:
    """Load version_tool.py from this folder by path (skill_lint allows stdlib imports only)."""
    path = Path(__file__).resolve().parent / "version_tool.py"
    spec = importlib.util.spec_from_file_location("version_tool", path)
    if spec is None or spec.loader is None:
        raise ImportError("version_tool.py cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


version_tool = _load_version_tool()

ORCHESTRATOR_PREFIXES = ("docs/", "requirements/", ".claude/skills/", ".claude/agents/")
ORCHESTRATOR_FILES = frozenset({"README.md", "CLAUDE.md"})
PROGRESS_DIR = "docs/plan/progress/"
STATE_REL = "docs/plan/STATE.md"
FORBIDDEN_SUFFIXES = (
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".tif",
    ".tiff",
    ".db",
    ".db-wal",
    ".db-shm",
    ".sqlite",
    ".log",
)
FORBIDDEN_PREFIXES = (
    "reports/real/",
    "real_data/",
    "tests/.generated/",
    "build/out/",
    PROGRESS_DIR,
)
NOREPLY_DOMAIN = "users.noreply.github.com"
MANIFEST_RE = re.compile(r"^(?:-\s+)?([AMD])\s+(\S.*)$")
TASK_LINE_RE = re.compile(r"^\s*-\s\[( |x)\]\s\*\*(M\d+-T\d+)\s·\s(.+?)\*\*")
LEDGER_HEADING_RE = re.compile(r"^## (M\d+-T\d+) · ")
LAST_COMMITTED_RE = re.compile(r"^- \*\*Last committed task:\*\*")
MILESTONE_RE = re.compile(r"M\d+")
ATTRIBUTION_PATH = Path("references") / "attribution.txt"
RESULT_LINE_RE = re.compile(r"^\s*-\s\*\*Result:\*\*\s*(.+)$")
RESULT_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\s*[–-]\s*")
COMMIT_TYPES = (
    "feat",
    "fix",
    "docs",
    "test",
    "refactor",
    "perf",
    "build",
    "ci",
    "chore",
    "style",
    "revert",
)
DEFAULT_TYPE = "feat"
BUMP_AUTO = "auto"
BUMP_CHOICES = (BUMP_AUTO, "major", "minor", "patch", "none")
CHANGELOG_REL = "docs/changelog.md"
SUBJECT_MAX = 72
BODY_WIDTH = 72


class ToolError(Exception):
    """A failed check (exit 1), nothing to commit (exit 2) or push failure (exit 3)."""

    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Entry:
    action: str
    path: str


@dataclass(frozen=True)
class Evaluation:
    title: str
    manifest: tuple[Entry, ...]
    changed: tuple[str, ...]
    unchanged_listed: tuple[str, ...]


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    root: Path = version_tool.default_root()
    return root


def run_git(root: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run git in the repo without a shell; paths are always literal."""
    return subprocess.run(
        ["git", "--literal-pathspecs", *args],
        cwd=root,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        # Hook output (pytest on a Windows console) may be in the ANSI code page; never crash on it.
        errors="replace",
        check=False,
    )


def git_out(root: Path, *args: str) -> str:
    proc = run_git(root, *args)
    if proc.returncode != 0:
        raise ToolError(f"ERROR: git {args[0]} failed: {proc.stderr.strip()}")
    return proc.stdout


def read_lines(path: Path) -> list[str]:
    """Split on \\n only, so that joining with \\n restores the file byte for byte."""
    return path.read_bytes().decode("utf-8").split("\n")


def milestone_of(task_id: str) -> str:
    return task_id.split("-", maxsplit=1)[0]


def normalize_path(raw: str) -> str:
    cleaned = raw.strip().strip("`").replace("\\", "/")
    if cleaned.startswith("./"):
        cleaned = cleaned[2:]
    parts = PurePosixPath(cleaned).parts
    if not cleaned or cleaned.startswith("/") or ".." in parts:
        raise ToolError(f"ERROR: unsafe path in manifest: {cleaned}")
    return cleaned


def progress_path(root: Path, task_id: str) -> Path:
    return root / "docs" / "plan" / "progress" / f"{task_id}.md"


def _files_section(lines: list[str]) -> tuple[int, int]:
    head = next((i for i, line in enumerate(lines) if line.strip() == "## Files"), None)
    if head is None:
        raise ToolError("ERROR: progress file has no '## Files' section")
    end = next((i for i in range(head + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return head, end


def read_manifest(root: Path, task_id: str) -> tuple[Entry, ...]:
    path = progress_path(root, task_id)
    if not path.is_file():
        raise ToolError(f"ERROR: no progress file for {task_id}; record its files first")
    lines = read_lines(path)
    head, end = _files_section(lines)
    entries: list[Entry] = []
    for idx in range(head + 1, end):
        text = lines[idx].strip()
        if not text:
            continue
        match = MANIFEST_RE.match(text)
        if match is None:
            raise ToolError(f"ERROR: manifest line {idx + 1}: expected 'A|M|D path'")
        entries.append(Entry(match.group(1), normalize_path(match.group(2))))
    return _validated(entries)


def _validated(entries: list[Entry]) -> tuple[Entry, ...]:
    paths = [e.path for e in entries]
    if len(set(paths)) != len(paths):
        raise ToolError("ERROR: duplicate path in manifest")
    if any(p.startswith(PROGRESS_DIR) for p in paths):
        raise ToolError("ERROR: the progress file itself must not be in the manifest")
    return tuple(entries)


def parse_porcelain(output: str) -> list[str]:
    """Paths from `git status --porcelain=v1 -z`; a rename also yields its old path."""
    fields = output.split("\0")
    paths: list[str] = []
    idx = 0
    while idx < len(fields):
        field = fields[idx]
        idx += 1
        if len(field) < 4:
            continue
        paths.append(field[3:])
        if field[0] in "RC" or field[1] in "RC":
            if idx < len(fields) and fields[idx]:
                paths.append(fields[idx])
            idx += 1
    return paths


def changed_paths(root: Path) -> list[str]:
    output = git_out(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    return sorted(set(parse_porcelain(output)))


def is_orchestrator_path(path: str) -> bool:
    return path in ORCHESTRATOR_FILES or path.startswith(ORCHESTRATOR_PREFIXES)


def find_title(root: Path, task_id: str) -> str:
    milestone = milestone_of(task_id)
    for tid, title in plan_tasks(root, milestone):
        if tid == task_id:
            return title
    raise ToolError(f"ERROR: task {task_id} not found in docs/plan/{milestone}-*.md")


def find_result(root: Path, task_id: str) -> str | None:
    """The task's **Result** text without its leading date, or None if not written yet."""
    for path in sorted((root / "docs" / "plan").glob(f"{milestone_of(task_id)}-*.md")):
        inside = False
        for raw in read_lines(path):
            line = raw.rstrip("\r")
            task = TASK_LINE_RE.match(line)
            if task is not None:
                inside = task.group(2) == task_id
                continue
            result = RESULT_LINE_RE.match(line) if inside else None
            if result is not None:
                return RESULT_DATE_RE.sub("", result.group(1).strip())
    return None


def plan_tasks(root: Path, milestone: str) -> list[tuple[str, str]]:
    """(ID, title) of every task line in the milestone file(s); dropped tasks are skipped."""
    found: list[tuple[str, str]] = []
    for path in sorted((root / "docs" / "plan").glob(f"{milestone}-*.md")):
        for line in read_lines(path):
            match = TASK_LINE_RE.match(line.rstrip("\r"))
            if match is not None:
                found.append((match.group(2), match.group(3)))
    return found


def evaluate(root: Path, task_id: str) -> Evaluation:
    """Manifest versus one git status. Unexpected changes are fatal."""
    title = find_title(root, task_id)
    manifest = read_manifest(root, task_id)
    listed = {e.path for e in manifest}
    changed = changed_paths(root)
    unexpected = [p for p in changed if p not in listed and not is_orchestrator_path(p)]
    if unexpected:
        raise ToolError("FAIL unexpected: " + ", ".join(unexpected) + " (nothing staged)")
    unchanged = tuple(e.path for e in manifest if e.path not in changed)
    return Evaluation(title, manifest, tuple(changed), unchanged)


def cmd_check(root: Path, task_id: str) -> int:
    evaluation = evaluate(root, task_id)
    print("PASS manifest and working tree")
    for path in evaluation.unchanged_listed:
        print(f"WARN listed-but-unchanged: {path}")
    if not evaluation.changed:
        raise ToolError("NOTHING to commit", 2)
    print(f"OK check: {len(evaluation.changed)} file(s) would be committed")
    return 0


def _action_for(root: Path, path: str) -> str:
    tracked = run_git(root, "cat-file", "-e", f"HEAD:{path}").returncode == 0
    if (root / path).exists():
        return "M" if tracked else "A"
    if tracked:
        return "D"
    raise ToolError(f"ERROR: {path} does not exist and is not in HEAD")


def insert_entries(lines: list[str], new_lines: list[str]) -> list[str]:
    """Insert manifest lines at the end of the ## Files section (creating it if needed)."""
    if not any(line.strip() == "## Files" for line in lines):
        lines = [*lines, "", "## Files"]
    head, end = _files_section(lines)
    at = end
    while at > head + 1 and lines[at - 1].strip() == "":
        at -= 1
    return [*lines[:at], *new_lines, *lines[at:]]


def cmd_add_files(root: Path, task_id: str, paths: Sequence[str]) -> int:
    path = progress_path(root, task_id)
    exists = path.is_file()
    lines = read_lines(path) if exists else [f"# {task_id} progress", "", "## Files", ""]
    known = {e.path for e in read_manifest(root, task_id)} if exists else set()
    added: list[str] = []
    for raw in paths:
        clean = normalize_path(raw)
        if clean in known or clean in {a.split(" ", 1)[1] for a in added}:
            continue
        added.append(f"{_action_for(root, clean)} {clean}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("\n".join(insert_entries(lines, added)).encode("utf-8"))
    print(f"added {len(added)} path(s) to the {task_id} manifest")
    return 0


def ledger_text(existing: str | None, milestone: str, entry: list[str]) -> str:
    base = existing if existing is not None else f"# {milestone} change ledger\n\n"
    if not base.endswith("\n"):
        base += "\n"
    if existing is not None and not base.endswith("\n\n"):
        base += "\n"
    return base + "\n".join(entry) + "\n"


def ledger_entry(
    task_id: str, title: str, bumped: tuple[str, str] | None, files: list[str]
) -> list[str]:
    heading = f"## {task_id} · {title}"
    if bumped is not None:
        heading += f" (v{bumped[1]})"
    return [heading, *[f"- {p}" for p in files]]


def has_ledger_entry(text: str, task_id: str) -> bool:
    return any(line.startswith(f"## {task_id} · ") for line in text.split("\n"))


def set_last_committed(text: str, task_id: str) -> str:
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if LAST_COMMITTED_RE.match(line.rstrip("\r")):
            ending = "\r" if line.endswith("\r") else ""
            lines[idx] = f"- **Last committed task:** {task_id}{ending}"
            return "\n".join(lines)
    raise ToolError("ERROR: docs/plan/STATE.md has no 'Last committed task' line")


def summary_from_title(title: str) -> str:
    """Conventional-commit summary: lower-case first letter (keep acronyms), no final period."""
    text = title.strip().rstrip(".").strip()
    if len(text) > 1 and text[0].isupper() and not text[1].isupper():
        text = text[0].lower() + text[1:]
    return text


def commit_subject(commit_type: str, task_id: str, summary: str) -> str:
    """`<type>(<ID>): <summary>`, at most SUBJECT_MAX characters."""
    if commit_type not in COMMIT_TYPES:
        raise ToolError(f"ERROR: type '{commit_type}' is not one of: " + ", ".join(COMMIT_TYPES))
    text = summary_from_title(summary)
    if not text or "\n" in text:
        raise ToolError("ERROR: summary must be one non-empty line")
    subject = f"{commit_type}({task_id}): {text}"
    if len(subject) > SUBJECT_MAX:
        raise ToolError(
            f"ERROR: subject is {len(subject)} characters (max {SUBJECT_MAX}); "
            "pass a shorter --summary"
        )
    return subject


def commit_message(subject: str, body: str | None, footer: str | None = None) -> str:
    """Subject, body wrapped at BODY_WIDTH (if any), optional footer paragraph, attribution."""
    attribution = (Path(__file__).resolve().parent.parent / ATTRIBUTION_PATH).read_text(
        encoding="utf-8"
    )
    parts = [subject]
    if body:
        parts.append(
            textwrap.fill(body, width=BODY_WIDTH, break_long_words=False, break_on_hyphens=False)
        )
    if footer:
        parts.append(footer)
    parts.append(attribution.strip())
    return "\n\n".join(parts) + "\n"


def is_task_subject(subject: str, task_id: str) -> bool:
    """`<type>(<ID>): …` or `<type>(<ID>)!: …`; the legacy `<ID>: …` still counts."""
    tid = re.escape(task_id)
    return re.match(rf"^(?:[a-z]+\({tid}\)!?|{tid}): ", subject) is not None


def _optional_bytes(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _restore(path: Path, original: bytes | None) -> None:
    if original is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(original)


def _commit_staged(root: Path, message: str) -> None:
    proc = run_git(root, "commit", "-F", "-", stdin=message)
    if proc.returncode != 0:
        output = (proc.stdout + proc.stderr).strip()
        raise ToolError(f"ERROR: commit aborted (hook or git refused):\n{output}")


def _head_summary(root: Path) -> tuple[str, int]:
    sha = git_out(root, "rev-parse", "--short", "HEAD").strip()
    files = git_out(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "HEAD")
    return sha, len([line for line in files.splitlines() if line.strip()])


def bump_part(commit_type: str, bump: str) -> str | None:
    """Version part for this task: the type rule (auto), an override, or None (no bump)."""
    if bump == BUMP_AUTO:
        part: str | None = version_tool.part_for_type(commit_type)
        return part
    return None if bump == "none" else bump


def stamp_changelog(text: str, task_id: str, version: str) -> str | None:
    """Append ` · v<version>` to the first unstamped `## ` heading of the task; None if absent."""
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if line.startswith("## ") and f"· {task_id} " in line and " · v" not in line:
            ending = "\r" if line.endswith("\r") else ""
            body = line[: len(line) - len(ending)]
            lines[idx] = f"{body} · v{version}{ending}"
            return "\n".join(lines)
    return None


def _stamp_changelog_file(root: Path, task_id: str, version: str) -> None:
    changelog = root / CHANGELOG_REL
    if not changelog.is_file():
        print(f"WARN changelog {CHANGELOG_REL} not found")
        return
    stamped = stamp_changelog(changelog.read_bytes().decode("utf-8"), task_id, version)
    if stamped is None:
        print(f"WARN changelog heading for {task_id} not found")
        return
    changelog.write_bytes(stamped.encode("utf-8"))


def _apply_version(root: Path, task_id: str, part: str | None) -> tuple[str, str] | None:
    """Bump the three version files and stamp the changelog; (old, new) or None if no bump."""
    if part is None:
        return None
    try:
        old, new = version_tool.bump(root, part)
    except version_tool.VersionError as exc:
        raise ToolError(f"ERROR: version: {exc}") from exc
    _stamp_changelog_file(root, task_id, new)
    return old, new


def version_footer(bumped: tuple[str, str] | None) -> str | None:
    return None if bumped is None else f"Version {bumped[0]} → {bumped[1]}."


def cmd_task(
    root: Path,
    task_id: str,
    commit_type: str = DEFAULT_TYPE,
    summary: str | None = None,
    bump: str = BUMP_AUTO,
) -> int:
    evaluation = evaluate(root, task_id)
    subject = commit_subject(commit_type, task_id, summary or evaluation.title)
    for path in evaluation.unchanged_listed:
        print(f"WARN listed-but-unchanged: {path}")
    if not evaluation.changed:
        raise ToolError("NOTHING to commit", 2)
    milestone = milestone_of(task_id)
    ledger = root / "docs" / "plan" / "changes" / f"{milestone}.md"
    state = root / STATE_REL
    if not state.is_file():
        raise ToolError("ERROR: docs/plan/STATE.md not found")
    old_ledger = _optional_bytes(ledger)
    old_state = state.read_bytes()
    old_ledger_text = old_ledger.decode("utf-8") if old_ledger is not None else None
    if old_ledger_text is not None and has_ledger_entry(old_ledger_text, task_id):
        raise ToolError(f"ERROR: {task_id} already has a ledger entry")
    new_state = set_last_committed(old_state.decode("utf-8"), task_id)
    part = bump_part(commit_type, bump)
    version_files = [*version_tool.VERSION_PATHS, CHANGELOG_REL] if part is not None else []
    originals = {rel: _optional_bytes(root / rel) for rel in version_files}
    recorded = [p for p in evaluation.changed if p != STATE_REL]
    stage = sorted(
        {*evaluation.changed, STATE_REL, ledger.relative_to(root).as_posix(), *version_files}
    )
    try:
        bumped = _apply_version(root, task_id, part)
        entry = ledger_entry(task_id, evaluation.title, bumped, recorded)
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_bytes(ledger_text(old_ledger_text, milestone, entry).encode("utf-8"))
        state.write_bytes(new_state.encode("utf-8"))
        message = commit_message(subject, find_result(root, task_id), version_footer(bumped))
        _stage_and_commit(root, stage, message)
    except BaseException:  # any failure: undo the ledger/STATE/version edits so a re-run works
        _restore(ledger, old_ledger)
        state.write_bytes(old_state)
        for rel, data in originals.items():
            _restore(root / rel, data)
        run_git(root, "reset", "-q", "--", *stage)
        raise
    sha, count = _head_summary(root)
    progress_path(root, task_id).unlink(missing_ok=True)
    if bumped is not None:
        print(f"VERSION {bumped[0]} -> {bumped[1]}")
    print(f"OK {sha} {count} files")
    return 0


def _stage_and_commit(root: Path, paths: list[str], message: str) -> None:
    add = run_git(root, "add", "--", *paths)
    if add.returncode != 0:
        raise ToolError(f"ERROR: git add failed: {add.stderr.strip()}")
    _commit_staged(root, message)


def outgoing_subjects(root: Path) -> list[str]:
    output = git_out(root, "log", "--format=%s", "origin/main..HEAD")
    return [line for line in output.splitlines() if line]


def main_subjects(root: Path) -> list[str]:
    """Subjects of every commit on main up to HEAD: a task pushed earlier in the milestone
    (owner request) still counts as committed."""
    output = git_out(root, "log", "--format=%s", "HEAD")
    return [line for line in output.splitlines() if line]


def outgoing_files(root: Path) -> list[str]:
    output = git_out(root, "diff", "--name-only", "--no-renames", "origin/main", "HEAD")
    return [line for line in output.splitlines() if line]


def is_forbidden(path: str) -> bool:
    name = PurePosixPath(path).name
    return (
        path.lower().endswith(FORBIDDEN_SUFFIXES)
        or path.startswith(FORBIDDEN_PREFIXES)
        or name == ".env"
        or name.startswith(".env.")
    )


def check_branch_clean(root: Path) -> list[str]:
    branch = git_out(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    problems = [] if branch == "main" else [f"on branch '{branch}', not main"]
    if changed_paths(root):
        problems.append("working tree has uncommitted changes")
    return problems


def check_ledger(root: Path, milestone: str) -> list[str]:
    ledger = root / "docs" / "plan" / "changes" / f"{milestone}.md"
    if not ledger.is_file():
        return [f"no ledger docs/plan/changes/{milestone}.md"]
    ledger_ids = [
        match.group(1)
        for match in (LEDGER_HEADING_RE.match(line) for line in read_lines(ledger))
        if match is not None
    ]
    planned = [tid for tid, _ in plan_tasks(root, milestone)]
    subjects = main_subjects(root)
    problems = []
    missing_ledger = [tid for tid in planned if tid not in ledger_ids]
    if missing_ledger:
        problems.append("not in ledger: " + ", ".join(missing_ledger))
    missing_commit = [
        tid for tid in ledger_ids if not any(is_task_subject(s, tid) for s in subjects)
    ]
    if missing_commit:
        problems.append("no commit on main: " + ", ".join(missing_commit))
    return problems


def check_fast_forward(root: Path) -> list[str]:
    if run_git(root, "rev-parse", "--verify", "-q", "origin/main").returncode != 0:
        return ["origin/main not found after fetch"]
    ancestor = run_git(root, "merge-base", "--is-ancestor", "origin/main", "HEAD")
    if ancestor.returncode != 0:
        return ["remote is behind or diverged; never rebase, merge or force here"]
    return []


def check_forbidden(root: Path) -> list[str]:
    count = sum(is_forbidden(p) for p in outgoing_files(root))
    if count:
        return [f"{count} outgoing file(s) are office, database, log, or real/generated data"]
    return []


def check_authors(root: Path) -> list[str]:
    emails = git_out(root, "log", "--format=%ae", "origin/main..HEAD").split()
    domains = {e.rpartition("@")[2] if "@" in e else "(no domain)" for e in emails}
    bad = sorted(d for d in domains if d != NOREPLY_DOMAIN)
    return [f"author domain(s) not no-reply: {', '.join(bad)}"] if bad else []


def _roadmap_statuses(lines: list[str], status_cell: int) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in lines:
        cells = line.split("|")
        if len(cells) > status_cell and re.fullmatch(r"\s*M\d+\s*", cells[1]):
            found[cells[1].strip()] = cells[status_cell].strip().split("(")[0].strip()
    return found


def check_roadmap(root: Path) -> list[str]:
    readme = root / "docs" / "roadmap.md"
    plan_readme = root / "docs" / "plan" / "README.md"
    if not readme.is_file() or not plan_readme.is_file():
        return ["docs/roadmap.md or docs/plan/README.md missing"]
    plan = _roadmap_statuses(read_lines(plan_readme), 4)
    roadmap = _roadmap_statuses(read_lines(readme), 3)
    differ = sorted(k for k, v in plan.items() if roadmap.get(k) != v)
    return (
        [f"docs/roadmap.md differs from docs/plan/README.md: {', '.join(differ)}"] if differ else []
    )


def check_tag(root: Path, milestone: str) -> list[str]:
    tag = f"{milestone}-done"
    if run_git(root, "rev-parse", "-q", "--verify", f"refs/tags/{tag}").returncode == 0:
        return [f"tag {tag} already exists"]
    return []


def run_checks(root: Path, milestone: str) -> list[tuple[str, list[str]]]:
    return [
        ("branch and clean tree", check_branch_clean(root)),
        ("ledger complete", check_ledger(root, milestone)),
        ("fast-forward only", check_fast_forward(root)),
        ("no forbidden outgoing files", check_forbidden(root)),
        ("no-reply author emails", check_authors(root)),
        ("roadmap matches plan", check_roadmap(root)),
        ("tag free", check_tag(root, milestone)),
    ]


def _print_results(results: list[tuple[str, list[str]]]) -> bool:
    ok = True
    for name, problems in results:
        if problems:
            ok = False
            print(f"FAIL {name}: {'; '.join(problems)}")
        else:
            print(f"PASS {name}")
    return ok


def _publish(root: Path, milestone: str) -> int:
    tag = f"{milestone}-done"
    created = run_git(root, "tag", tag)
    if created.returncode != 0:
        raise ToolError(f"ERROR: could not create tag {tag}: {created.stderr.strip()}")
    if run_git(root, "push", "origin", "main").returncode != 0:
        run_git(root, "tag", "-d", tag)
        print("PUSH FAILED (main); tag removed locally, everything stays committed; retry later")
        return 3
    if run_git(root, "push", "origin", tag).returncode != 0:
        print(f"PUSH FAILED (tag); main was pushed. Retry with: git push origin {tag}")
        return 3
    print(f"PUSHED {milestone} and tag {tag}")
    return 0


def cmd_push(root: Path, milestone: str, dry_run: bool) -> int:
    if MILESTONE_RE.fullmatch(milestone) is None:
        raise ToolError(f"ERROR: milestone must look like M0, got '{milestone}'")
    fetch = run_git(root, "fetch", "origin")
    if fetch.returncode != 0:
        first_line = (fetch.stderr.strip().splitlines() or ["no output"])[0]
        print(f"FAIL fetch origin: {first_line}")
        return 3
    if not _print_results(run_checks(root, milestone)):
        print("NOTHING pushed")
        return 1
    tasks = len(plan_tasks(root, milestone))
    commits = len(outgoing_subjects(root))
    files = len(outgoing_files(root))
    summary = f"SUMMARY {milestone}: {tasks} task(s), {commits} commit(s), {files} file(s)"
    print(summary)
    if dry_run:
        print("DRY RUN: all checks passed; nothing pushed")
        return 0
    return _publish(root, milestone)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="commit_tool", description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root(), help="repo root")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="verify manifest against git (no writes)")
    check.add_argument("task_id")
    add = sub.add_parser("add-files", help="record files in the task manifest")
    add.add_argument("task_id")
    add.add_argument("paths", nargs="+")
    task = sub.add_parser("task", help="commit exactly the manifest files of one task")
    task.add_argument("task_id")
    task.add_argument(
        "--type",
        dest="commit_type",
        default=DEFAULT_TYPE,
        choices=COMMIT_TYPES,
        help=f"conventional-commit type (default {DEFAULT_TYPE})",
    )
    task.add_argument(
        "--summary", help="imperative subject text (default: the task title, lower-cased)"
    )
    task.add_argument(
        "--bump",
        choices=BUMP_CHOICES,
        default=BUMP_AUTO,
        help="version part to raise: auto (feat minor, fix patch, others none), major, minor, "
        "patch or none (default auto)",
    )
    push = sub.add_parser("push", help="check and push a finished milestone")
    push.add_argument("milestone", help="for example M0")
    push.add_argument("--dry-run", action="store_true", help="run the checks only")
    return parser


def dispatch(args: argparse.Namespace) -> int:
    root: Path = args.root
    if args.command == "check":
        return cmd_check(root, args.task_id)
    if args.command == "add-files":
        return cmd_add_files(root, args.task_id, args.paths)
    if args.command == "task":
        return cmd_task(root, args.task_id, args.commit_type, args.summary, args.bump)
    return cmd_push(root, args.milestone, args.dry_run)


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 1
    try:
        return dispatch(args)
    except ToolError as exc:
        print(exc)
        return exc.code


if __name__ == "__main__":
    raise SystemExit(main())
