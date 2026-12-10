"""Plan harness: next, status, mark and lint over the docs/plan milestone files.

Stdlib only, offline. Used by the docsearch-phase skill.
Exit codes: 0 ok, 1 invalid input or check failed, 2 nothing runnable.
Only the task line and its Result line are ever changed by `mark`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

TASK_RE = re.compile(r"^\s*-\s\[( |x)\]\s\*\*(M\d+-T\d+)\s·\s(.+?)\*\*")
FIELD_RE = re.compile(r"^\s*-\s\*\*(Files|Depends on|Do|Done when|Result):\*\*(.*)$")
RESULT_RE = re.compile(r"^(\s*-\s\*\*Result:\*\*)")
CHECKBOX_RE = re.compile(r"^(\s*-\s\[)[ x](\])")
DONE_BOX_RE = re.compile(r"^\s*-\s\[x\]")
IN_PROGRESS_TAIL = re.compile(r"\s_\(in progress\)_\s*$")
BLOCKED_TAIL = re.compile(r"\s_\(blocked: (.*)\)_\s*$")
TAIL_MARKERS = re.compile(r"(\s_\(in progress\)_|\s_\(blocked: .*\)_)\s*$")
ID_RE = re.compile(r"M(\d+)-T(\d+)")
RANGE_RE = re.compile(r"(M\d+-T\d+)\s*(?:…|\.\.\.)\s*(M\d+-T\d+)")
MILESTONE_ROW_RE = re.compile(r"^\|\s*(M\d+)\s*\|")
REQUIRED_FIELDS = ("Files", "Depends on", "Do", "Done when", "Result")
NO_DEPENDENCY = frozenset({"", "\u2013", "-"})
PLAN_DIR_PARTS = ("docs", "plan")


class PlanError(Exception):
    """Invalid input or a failed plan check (exit 1)."""


@dataclass(frozen=True)
class Milestone:
    key: str
    file_name: str
    status: str


@dataclass(frozen=True)
class Task:
    task_id: str
    title: str
    milestone: str
    done: bool
    in_progress: bool
    blocked: str | None
    deps: tuple[str, ...]
    fields: frozenset[str]


@dataclass(frozen=True)
class Plan:
    milestones: tuple[Milestone, ...]
    tasks: tuple[Task, ...]


@dataclass(frozen=True)
class Resolved:
    ids: tuple[str, ...]
    owners: tuple[str, ...]
    problems: tuple[str, ...]


@dataclass(frozen=True)
class Choice:
    task: Task | None
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Mark:
    kind: str  # in-progress | blocked | done | open
    text: str = ""


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "CLAUDE.md").is_file():
            return candidate
    return Path.cwd()


def plan_dir(root: Path) -> Path:
    return root.joinpath(*PLAN_DIR_PARTS)


def read_lines(path: Path) -> list[str]:
    """Split on \\n only, so that joining with \\n restores the file byte for byte."""
    return path.read_bytes().decode("utf-8").split("\n")


def write_lines(path: Path, lines: list[str]) -> None:
    path.write_bytes("\n".join(lines).encode("utf-8"))


def task_id_of(line: str) -> str:
    match = TASK_RE.match(line.rstrip("\r"))
    return match.group(2) if match else ""


def parse_milestones(lines: list[str]) -> list[Milestone]:
    """Rows of the milestone table in docs/plan/README.md, in table order."""
    found: list[Milestone] = []
    for line in lines:
        if MILESTONE_ROW_RE.match(line) is None:
            continue
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 5:
            continue
        link = re.search(r"\]\(([^)]+)\)", cells[3])
        found.append(Milestone(cells[1], link.group(1) if link else "", cells[4]))
    return found


def task_spans(lines: list[str]) -> list[tuple[int, int]]:
    """(start, end) line indexes of each task block; end is exclusive."""
    starts = [i for i, line in enumerate(lines) if TASK_RE.match(line.rstrip("\r"))]
    spans: list[tuple[int, int]] = []
    for pos, start in enumerate(starts):
        end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
        spans.append((start, _heading_cut(lines, start, end)))
    return spans


def _heading_cut(lines: list[str], start: int, end: int) -> int:
    for idx in range(start + 1, end):
        if lines[idx].startswith("## "):
            return idx
    return end


def field_values(block: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in block:
        match = FIELD_RE.match(line.rstrip("\r"))
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def dependency_tokens(value: str) -> tuple[str, ...]:
    tokens = [token.strip() for token in value.split(",")]
    return tuple(token for token in tokens if token not in NO_DEPENDENCY)


def parse_task(lines: list[str], start: int, end: int, milestone: str) -> Task:
    head = lines[start].rstrip("\r")
    match = TASK_RE.match(head)
    if match is None:
        raise PlanError(f"line {start + 1}: not a task line")
    values = field_values(lines[start + 1 : end])
    blocked = BLOCKED_TAIL.search(head)
    return Task(
        task_id=match.group(2),
        title=match.group(3),
        milestone=milestone,
        done=match.group(1) == "x",
        in_progress=IN_PROGRESS_TAIL.search(head) is not None,
        blocked=blocked.group(1) if blocked else None,
        deps=dependency_tokens(values.get("Depends on", "")),
        fields=frozenset(values),
    )


def parse_milestone_tasks(lines: list[str], key: str) -> list[Task]:
    return [parse_task(lines, start, end, key) for start, end in task_spans(lines)]


def load_plan(root: Path) -> Plan:
    base = plan_dir(root)
    milestones = parse_milestones(read_lines(base / "README.md"))
    tasks: list[Task] = []
    for ms in milestones:
        path = base / ms.file_name
        if ms.file_name and path.is_file():
            tasks.extend(parse_milestone_tasks(read_lines(path), ms.key))
    return Plan(tuple(milestones), tuple(tasks))


def _prefix(task_id: str) -> str:
    return task_id.split("-", maxsplit=1)[0]


def _number(task_id: str) -> int:
    return int(task_id.rsplit("T", maxsplit=1)[-1])


def expand_range(low: str, high: str, known: tuple[str, ...]) -> list[str] | None:
    """All known IDs of the same milestone between two endpoints (inclusive)."""
    if low not in known or high not in known or _prefix(low) != _prefix(high):
        return None
    lo, hi = _number(low), _number(high)
    return [t for t in known if _prefix(t) == _prefix(low) and lo <= _number(t) <= hi]


def resolve_token(token: str, known: tuple[str, ...], resolved: dict[str, list[str]]) -> None:
    """Add one dependency token to resolved['ids'|'owners'|'problems']."""
    range_match = RANGE_RE.fullmatch(token)
    if range_match is not None:
        expanded = expand_range(range_match.group(1), range_match.group(2), known)
        if expanded is None:
            resolved["problems"].append(f"bad dependency range '{token}'")
        else:
            resolved["ids"].extend(expanded)
    elif ID_RE.fullmatch(token):
        if token in known:
            resolved["ids"].append(token)
        else:
            resolved["problems"].append(f"unknown dependency {token}")
    else:
        resolved["owners"].append(token)


def resolve_dependencies(task: Task, known: tuple[str, ...]) -> Resolved:
    """Expand ranges; free text (e.g. 'owner runs survey') is an owner wait."""
    buckets: dict[str, list[str]] = {"ids": [], "owners": [], "problems": []}
    for token in task.deps:
        resolve_token(token, known, buckets)
    return Resolved(tuple(buckets["ids"]), tuple(buckets["owners"]), tuple(buckets["problems"]))


def blocking_reason(task: Task, known: tuple[str, ...], by_id: dict[str, Task]) -> str | None:
    if task.blocked is not None:
        return f"{task.task_id} blocked: {task.blocked}"
    resolved = resolve_dependencies(task, known)
    if resolved.problems:
        return f"{task.task_id}: {'; '.join(resolved.problems)}"
    if resolved.owners:
        return f"{task.task_id} waits on owner: {'; '.join(resolved.owners)}"
    unmet = [dep for dep in resolved.ids if not by_id[dep].done]
    if unmet:
        return f"{task.task_id} waits on {', '.join(unmet)}"
    return None


def choose_next(plan: Plan) -> Choice:
    """In-progress first; else the lowest runnable task; gate tasks last."""
    known = tuple(t.task_id for t in plan.tasks)
    by_id = {t.task_id: t for t in plan.tasks}
    open_tasks = [t for t in plan.tasks if not t.done]
    started = [t for t in open_tasks if t.in_progress and t.blocked is None]
    if started:
        return Choice(started[0], ())
    reasons: list[str] = []
    runnable: list[Task] = []
    for task in open_tasks:
        reason = blocking_reason(task, known, by_id)
        if reason is None:
            runnable.append(task)
        else:
            reasons.append(reason)
    ordinary = [t for t in runnable if not t.title.startswith("Gate")]
    chosen = ordinary or runnable
    if chosen:
        return Choice(chosen[0], ())
    return Choice(None, tuple(reasons) or ("no open tasks",))


def status_lines(plan: Plan) -> list[str]:
    lines: list[str] = []
    for ms in plan.milestones:
        tasks = [t for t in plan.tasks if t.milestone == ms.key]
        done = sum(t.done for t in tasks)
        started = sum(not t.done and t.in_progress and t.blocked is None for t in tasks)
        blocked = sum(not t.done and t.blocked is not None for t in tasks)
        open_count = len(tasks) - done - started - blocked
        lines.append(
            f"{ms.key} | open {open_count} | in progress {started} "
            f"| blocked {blocked} | done {done}"
        )
    return lines


def _duplicate_problems(plan: Plan) -> list[str]:
    counts = Counter(t.task_id for t in plan.tasks)
    return [f"duplicate task ID {tid}" for tid, n in sorted(counts.items()) if n > 1]


def _field_problems(plan: Plan) -> list[str]:
    return [
        f"{t.task_id}: missing field '{name}'"
        for t in plan.tasks
        for name in REQUIRED_FIELDS
        if name != "Files" and name not in t.fields
    ]


def is_gate(task: Task) -> bool:
    """Gate tasks run checks and write no files of their own."""
    return task.title.startswith("Gate")


def _files_warnings(plan: Plan) -> list[str]:
    """Non-gate tasks without a Files line: printed as warnings, not fatal."""
    return [
        f"{t.task_id}: no Files field"
        for t in plan.tasks
        if "Files" not in t.fields and not is_gate(t)
    ]


def _dependency_problems(plan: Plan) -> list[str]:
    known = tuple(t.task_id for t in plan.tasks)
    problems: list[str] = []
    for task in plan.tasks:
        for problem in resolve_dependencies(task, known).problems:
            problems.append(f"{task.task_id}: {problem}")
    return problems


def find_cycle(graph: dict[str, tuple[str, ...]]) -> list[str] | None:
    finished: set[str] = set()
    for start in graph:
        cycle = _visit(start, graph, finished, [])
        if cycle is not None:
            return cycle
    return None


def _visit(
    node: str, graph: dict[str, tuple[str, ...]], finished: set[str], path: list[str]
) -> list[str] | None:
    if node in path:
        return [*path[path.index(node) :], node]
    if node in finished:
        return None
    for nxt in graph.get(node, ()):
        cycle = _visit(nxt, graph, finished, [*path, node])
        if cycle is not None:
            return cycle
    finished.add(node)
    return None


def _cycle_problems(plan: Plan) -> list[str]:
    known = tuple(t.task_id for t in plan.tasks)
    graph = {t.task_id: resolve_dependencies(t, known).ids for t in plan.tasks}
    cycle = find_cycle(graph)
    return [] if cycle is None else [f"cyclic dependency: {' -> '.join(cycle)}"]


def _table_problems(root: Path, plan: Plan) -> list[str]:
    base = plan_dir(root)
    problems = [
        f"{ms.key}: milestone file '{ms.file_name}' missing"
        for ms in plan.milestones
        if not ms.file_name or not (base / ms.file_name).is_file()
    ]
    listed = {ms.file_name for ms in plan.milestones}
    for path in sorted(base.glob("M*-*.md")):
        if path.name not in listed:
            problems.append(f"milestone file '{path.name}' is not in the README table")
    return problems


def _prefix_problems(plan: Plan) -> list[str]:
    return [
        f"{t.task_id}: ID does not belong to milestone {t.milestone}"
        for t in plan.tasks
        if _prefix(t.task_id) != t.milestone
    ]


def _brief_problems(root: Path, plan: Plan) -> list[str]:
    current = next((ms for ms in plan.milestones if not ms.status.startswith("Done")), None)
    if current is None:
        return []
    brief_dir = plan_dir(root) / "briefs" / current.key
    if not brief_dir.is_dir():
        return []  # briefing for this milestone has not started yet (docsearch-phase section 1)
    return [
        f"{t.task_id}: missing brief docs/plan/briefs/{current.key}/{t.task_id}.md"
        for t in plan.tasks
        if t.milestone == current.key
        and _started(t)
        and not (brief_dir / f"{t.task_id}.md").is_file()
    ]


def _started(task: Task) -> bool:
    """A task needs its brief once work on it starts; open tasks may be briefed just in time."""
    return task.done or task.in_progress or task.blocked is not None


def lint_problems(root: Path, plan: Plan) -> list[str]:
    return (
        _table_problems(root, plan)
        + _duplicate_problems(plan)
        + _field_problems(plan)
        + _dependency_problems(plan)
        + _cycle_problems(plan)
        + _prefix_problems(plan)
        + _brief_problems(root, plan)
    )


def find_task_span(lines: list[str], task_id: str) -> tuple[int, int]:
    matches = [span for span in task_spans(lines) if task_id_of(lines[span[0]]) == task_id]
    if not matches:
        raise PlanError(f"unknown task {task_id}")
    if len(matches) > 1:
        raise PlanError(f"task {task_id} is defined more than once")
    return matches[0]


def locate_task(root: Path, task_id: str) -> tuple[Path, list[str]]:
    base = plan_dir(root)
    for ms in parse_milestones(read_lines(base / "README.md")):
        path = base / ms.file_name
        if ms.file_name and path.is_file():
            lines = read_lines(path)
            if any(task_id_of(lines[s]) == task_id for s, _ in task_spans(lines)):
                return path, lines
    raise PlanError(f"unknown task {task_id}")


def set_result(lines: list[str], start: int, end: int, value: str) -> None:
    for idx in range(start + 1, end):
        raw = lines[idx]
        match = RESULT_RE.match(raw.rstrip("\r"))
        if match is not None:
            ending = "\r" if raw.endswith("\r") else ""
            lines[idx] = f"{match.group(1)} {value}{ending}"
            return
    raise PlanError("task block has no Result line")


def _suffix(mark: Mark) -> str:
    if mark.kind == "in-progress":
        return " _(in progress)_"
    if mark.kind == "blocked":
        return f" _(blocked: {mark.text})_"
    return ""


def apply_mark(lines: list[str], task_id: str, mark: Mark, today: str) -> list[str]:
    """Return new lines with only the task line and its Result line changed."""
    if mark.kind in {"blocked", "done"} and (not mark.text or "\n" in mark.text):
        raise PlanError(f"--{mark.kind} needs a one-line text")
    start, end = find_task_span(lines, task_id)
    head = lines[start]
    ending = "\r" if head.endswith("\r") else ""
    content = head.rstrip("\r")
    was_done = DONE_BOX_RE.match(content) is not None
    checkbox = "x" if mark.kind == "done" else " "
    base = TAIL_MARKERS.sub("", content)
    base = CHECKBOX_RE.sub(lambda m: m.group(1) + checkbox + m.group(2), base, count=1)
    new = list(lines)
    new[start] = f"{base}{_suffix(mark)}{ending}"
    if mark.kind == "done":
        set_result(new, start, end, f"{today} \u2013 {mark.text.strip()}")
    elif was_done and mark.kind == "open":
        set_result(new, start, end, "_\u2013_")
    return new


def cmd_next(root: Path) -> int:
    choice = choose_next(load_plan(root))
    if choice.task is None:
        print("NONE runnable")
        for reason in choice.reasons[:10]:
            print(f"- {reason}")
        return 2
    task = choice.task
    brief = f"docs/plan/briefs/{task.milestone}/{task.task_id}.md"
    exists = "yes" if (root / brief).is_file() else "no"
    print(f"{task.task_id} | {task.title} | {brief} | {exists}")
    return 0


def cmd_status(root: Path) -> int:
    for line in status_lines(load_plan(root)):
        print(line)
    return 0


def cmd_lint(root: Path) -> int:
    plan = load_plan(root)
    problems = lint_problems(root, plan)
    for warning in _files_warnings(plan):
        print(f"warn: {warning}")
    for problem in problems:
        print(f"lint: {problem}")
    if problems:
        return 1
    print(f"lint OK: {len(plan.tasks)} tasks in {len(plan.milestones)} milestones")
    return 0


def cmd_mark(root: Path, task_id: str, mark: Mark) -> int:
    path, lines = locate_task(root, task_id)
    today = dt.date.today().isoformat()
    write_lines(path, apply_mark(lines, task_id, mark, today))
    print(f"marked {task_id}: {mark.kind}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="plan_tool", description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root(), help="repo root")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("next", help="print the next runnable task")
    sub.add_parser("status", help="counts per milestone")
    sub.add_parser("lint", help="check the plan files")
    mark = sub.add_parser("mark", help="change the state of one task")
    mark.add_argument("task_id", help="for example M0-T02")
    group = mark.add_mutually_exclusive_group(required=True)
    group.add_argument("--in-progress", action="store_true")
    group.add_argument("--blocked", metavar="WHY")
    group.add_argument("--done", metavar="RESULT")
    group.add_argument("--open", action="store_true")
    return parser


def _mark_from_args(args: argparse.Namespace) -> Mark:
    if args.in_progress:
        return Mark("in-progress")
    if args.blocked is not None:
        return Mark("blocked", args.blocked)
    if args.done is not None:
        return Mark("done", args.done)
    return Mark("open")


def dispatch(args: argparse.Namespace) -> int:
    root: Path = args.root
    if args.command == "next":
        return cmd_next(root)
    if args.command == "status":
        return cmd_status(root)
    if args.command == "lint":
        return cmd_lint(root)
    return cmd_mark(root, args.task_id, _mark_from_args(args))


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 1
    try:
        return dispatch(args)
    except PlanError as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
