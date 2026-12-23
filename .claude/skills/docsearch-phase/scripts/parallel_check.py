"""Run every step of ``scripts/check.ps1``, with the pytest steps split into parallel chunks.

    .venv\\Scripts\\python .claude/skills/docsearch-phase/scripts/parallel_check.py

The steps and the pytest markers are read from ``check.ps1``, so both run the same tests. Each
pytest step is cut by file into chunks. Two steps never share a process: a Qt timer left by a GUI
test would touch the data folder of a later non-GUI test. The files with time limits
(``QUIET_FILES``: real OCR workers, a started program) run last, with nothing beside them.
Prints one line per part, and the end
of the output of a failed part. Exit codes: 0 all passed, 1 a part failed, 2 bad arguments or
``check.ps1`` could not be read. Stdlib only.
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TEST_ROOTS = ("tests", ".claude/skills")
GUI_FOLDER = "tests/gui/"
# Real OCR workers run below normal priority: on a full CPU they starve and miss time limits.
QUIET_FILES = frozenset(
    f"tests/integration/test_{name}.py"
    for name in (
        "workers",
        "worker_crash_log",
        "worker_orphans",
        "pass_two_recovery",
        "pause_survives_index",
    )
) | {
    "tests/test_smoke_mcp.py",  # starts the program and gives it 30 s to exit
    "tests/unit/fields/contracts/test_reading_speed.py",  # a 2 s limit, about 1 s without load
}
STEP = re.compile(r'^\s*@\("([^"]+)",\s*\$(py|linter),\s*@\(([^)]*)\)\),?\s*$', re.MULTILINE)
PASSED = re.compile(r"(\d+) passed")
NOTHING_SELECTED = 5  # pytest: no test of this chunk has the marker
TAIL_LINES = 60
DEFAULT_WORKERS = 5
CHUNKS_PER_STEP = 14


@dataclass(frozen=True)
class Part:
    """One process of the check."""

    name: str
    command: tuple[str, ...]
    is_pytest: bool = False


def read_steps(script: str, python: str, linter: str) -> list[Part]:
    """The steps of ``check.ps1``; raises ``ValueError`` when a step line is not understood."""
    steps = [
        Part(name, (python if tool == "py" else linter, *re.findall(r'"([^"]*)"', args)))
        for name, tool, args in STEP.findall(script)
    ]
    block = script.partition("$steps = @(")[2].partition("\n)")[0]
    expected = sum(1 for line in block.splitlines() if line.strip().startswith("@("))
    if not steps or len(steps) != expected:
        raise ValueError(f"read {len(steps)} of {expected} steps in check.ps1")
    return [Part(s.name, s.command, s.command[1:3] == ("-m", "pytest")) for s in steps]


def cut(files: Sequence[tuple[str, int]], parts: int) -> list[list[str]]:
    """Cut ``(path, size)`` pairs, in order, into at most ``parts`` runs of about equal size."""
    total = sum(size for _path, size in files) or 1
    chunks: list[list[str]] = [[] for _ in range(parts)]
    done = 0
    for path, size in files:
        chunks[min(parts - 1, done * parts // total)].append(path)
        done += size
    return [chunk for chunk in chunks if chunk]


def split_step(step: Part, files: Sequence[tuple[str, int]], parts: int) -> list[Part]:
    """The chunks of a pytest step. GUI-folder files and the others are never in one chunk."""
    gui = [item for item in files if item[0].startswith(GUI_FOLDER)]
    other = [item for item in files if not item[0].startswith(GUI_FOLDER)]
    chunks = [*cut(gui, parts), *cut(other, parts)]
    extra = ("-p", "no:cacheprovider")
    return [
        Part(f"{step.name} {i}/{len(chunks)}", (*step.command, *extra, *chunk), is_pytest=True)
        for i, chunk in enumerate(chunks, start=1)
    ]


def _test_files() -> list[tuple[str, int]]:
    paths = [p for root in TEST_ROOTS for p in (REPO / root).rglob("test_*.py")]
    return [(p.relative_to(REPO).as_posix(), p.stat().st_size) for p in sorted(paths)]


def pytest_parts(
    steps: Sequence[Part], files: Sequence[tuple[str, int]]
) -> tuple[list[Part], list[Part]]:
    """The chunks that run side by side, and the quiet ones that run one after another."""
    busy = [item for item in files if item[0] not in QUIET_FILES]
    quiet = [item for item in files if item[0] in QUIET_FILES]
    chunks = [c for s in steps for c in split_step(s, busy, CHUNKS_PER_STEP)]
    alone = [replace(c, name=f"{s.name} quiet") for s in steps for c in split_step(s, quiet, 1)]
    return chunks, alone


def _skill_types(python: str) -> Part:
    """The last step of ``check.ps1``: strict types of the skill scripts."""
    scripts = sorted((REPO / ".claude" / "skills").glob("*/scripts/*.py"))
    names = [p.relative_to(REPO).as_posix() for p in scripts]
    return Part("mypy skill scripts", (python, "-m", "mypy", "--strict", *names))


def passed_count(output: str) -> int:
    """The number of passed tests in the last line of a pytest run."""
    lines = output.strip().splitlines()
    found = PASSED.search(lines[-1]) if lines else None
    return int(found[1]) if found else 0


def run_part(part: Part) -> tuple[bool, int]:
    """Run one part and print its line; returns (passed, number of passed tests)."""
    start = time.monotonic()
    with tempfile.TemporaryFile() as log:
        code = subprocess.call(part.command, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    good = code == 0 or (part.is_pytest and code == NOTHING_SELECTED)
    lines = output.strip().splitlines() or [""]
    text = f"{'OK  ' if good else 'FAIL'} {part.name} {time.monotonic() - start:.0f}s {lines[-1]}"
    if not good:
        text = "\n".join([text, *(f"    {line}" for line in lines[-TAIL_LINES:])])
    print(text, flush=True)
    return good, passed_count(output) if part.is_pytest else 0


def run_only(parts: Sequence[Part], names: Sequence[str]) -> int:
    """Run the parts called ``names`` again, one after another; never prints ``CHECK OK``."""
    chosen = [part for part in parts if part.name in names]
    if len(chosen) != len(set(names)):
        sys.stderr.write("unknown part: see --dry-run\n")
        return 2
    good = all([run_part(part)[0] for part in chosen])
    print(f"{'PARTS OK' if good else 'PARTS FAILED'}: {len(chosen)} of {len(parts)} parts")
    return 0 if good else 1


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--workers", type=int, choices=range(1, 9), default=DEFAULT_WORKERS, help="processes"
    )
    parser.add_argument("--dry-run", action="store_true", help="list the parts, run nothing")
    parser.add_argument(
        "--only",
        action="append",
        metavar="PART",
        help='run only this part, one after another, e.g. "pytest 17/28" (repeatable)',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool; returns the exit code."""
    args = build_parser().parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    scripts = REPO / ".venv" / "Scripts"
    python = str(scripts / "python.exe")
    try:
        text = (REPO / "scripts" / "check.ps1").read_text(encoding="utf-8")
        steps = read_steps(text, python, str(scripts / "lint-imports.exe"))
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"cannot read the steps: {exc}\n")
        return 2
    files = _test_files()
    # The short static steps run first and one after another: mypy runs share one cache.
    static = [*(s for s in steps if not s.is_pytest), _skill_types(python)]
    chunks, quiet = pytest_parts([s for s in steps if s.is_pytest], files)
    if args.dry_run:
        for part in (*static, *chunks, *quiet):
            print(part.name)
        return 0
    if args.only:
        return run_only([*static, *chunks, *quiet], args.only)
    start = time.monotonic()
    parts = [*static, *chunks, *quiet]  # the order of ``results``
    results = [run_part(part) for part in static]
    with ThreadPoolExecutor(args.workers) as pool:
        results.extend(pool.map(run_part, chunks))
    results.extend(run_part(part) for part in quiet)
    failed = [part.name for part, (ok, _count) in zip(parts, results, strict=True) if not ok]
    good = not failed
    tests = sum(count for _ok, count in results)
    print(
        f"{'CHECK OK' if good else 'CHECK FAILED'}: {tests} tests, {time.monotonic() - start:.0f}s"
    )
    if failed:  # the last line, so that a cut-off log still names them
        print(f"failed parts: {', '.join(failed)}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
