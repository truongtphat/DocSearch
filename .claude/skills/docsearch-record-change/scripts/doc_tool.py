"""Safe doc edits: append a decision and add a changelog entry (docsearch-record-change).

Stdlib only, offline. Exit codes: 0 ok, 1 invalid input (nothing is written).

Why this exists: hand-written one-off edit scripts once emptied docs/decisions.md because a
non-ASCII character hit the console encoding. This tool always reads and writes UTF-8, keeps
the file's line endings, refuses to write a result shorter than the original, and replaces
the file atomically (temp file in the same folder, then ``os.replace``).

Usage:
  doc_tool.py decision --file ENTRY.md      # ENTRY.md starts with "## D-NNN · Title"
  doc_tool.py changelog --file ENTRY.md     # ENTRY.md starts with "## YYYY-MM-DD · Title"
Write ENTRY.md with the editor/Write tool (UTF-8), not through a shell here-document.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

DECISIONS = Path("docs") / "decisions.md"
CHANGELOG = Path("docs") / "changelog.md"
DECISION_HEADING = re.compile(r"^## D-(\d{3}) · ", re.MULTILINE)
CHANGELOG_HEADING = re.compile(r"^## \d{4}-\d{2}-\d{2} · ", re.MULTILINE)
SEPARATOR = "\n---\n"


class DocToolError(Exception):
    """Invalid entry or file (exit 1); nothing was written."""


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "CLAUDE.md").is_file():
            return candidate
    raise DocToolError("repo root (CLAUDE.md) not found")


def read_text(path: Path) -> tuple[str, str]:
    """Return ``(text with LF endings, line ending of the file)``; raises when missing."""
    if not path.is_file():
        raise DocToolError(f"missing file: {path.name}")
    raw = path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), newline


def write_atomic(path: Path, text: str, newline: str, old_size: int) -> None:
    """Write ``text`` as UTF-8 with ``newline`` endings; refuse a result shorter than before."""
    data = text.replace("\n", newline).encode("utf-8")
    if len(data) < old_size:
        raise DocToolError(f"refusing to shrink {path.name}: {len(data)} < {old_size} bytes")
    handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        Path(temp_name).replace(path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise


def read_entry(entry_file: Path) -> str:
    """The entry text (LF endings, one trailing newline); raises when empty."""
    entry = entry_file.read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not entry:
        raise DocToolError("entry file is empty")
    return entry + "\n"


def next_decision_number(text: str) -> int:
    """The next free D-number (highest existing + 1; 1 for an empty file)."""
    numbers = [int(match) for match in DECISION_HEADING.findall(text)]
    return max(numbers, default=0) + 1


def add_decision(root: Path, entry_file: Path) -> str:
    """Append a decision entry; its D-number must be the next free one. Returns its heading."""
    entry = read_entry(entry_file)
    heading = DECISION_HEADING.match(entry)
    if heading is None:
        raise DocToolError('entry must start with "## D-NNN · Title"')
    path = root / DECISIONS
    text, newline = read_text(path)
    expected = next_decision_number(text)
    if int(heading.group(1)) != expected:
        raise DocToolError(f"decision number must be D-{expected:03d}")
    new_text = text.rstrip("\n") + "\n\n" + entry
    write_atomic(path, new_text, newline, len(path.read_bytes()))
    return entry.splitlines()[0]


def add_changelog(root: Path, entry_file: Path) -> str:
    """Insert a changelog entry above the newest one (below the format block). Returns heading."""
    entry = read_entry(entry_file)
    if CHANGELOG_HEADING.match(entry) is None:
        raise DocToolError('entry must start with "## YYYY-MM-DD · Title"')
    path = root / CHANGELOG
    text, newline = read_text(path)
    split = text.find(SEPARATOR)
    if split < 0:
        raise DocToolError('changelog has no "---" separator line')
    cut = split + len(SEPARATOR)
    body = text[cut:].lstrip("\n")
    new_text = text[:cut] + "\n" + entry + "\n" + body
    write_atomic(path, new_text, newline, len(path.read_bytes()))
    return entry.splitlines()[0]


def build_parser() -> argparse.ArgumentParser:
    """Command line: ``decision`` and ``changelog``, each with ``--file`` and ``--root``."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, helptext in (
        ("decision", "append a decision to docs/decisions.md"),
        ("changelog", "add an entry to docs/changelog.md"),
    ):
        command = sub.add_parser(name, help=helptext)
        command.add_argument("--file", type=Path, required=True, help="entry text file (UTF-8)")
        command.add_argument("--root", type=Path, default=None, help="repo root")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command; print the added heading, or the error on stderr (exit 1)."""
    args = build_parser().parse_args(argv)
    try:
        root = args.root if args.root is not None else default_root()
        if args.command == "decision":
            heading = add_decision(root, args.file)
        else:
            heading = add_changelog(root, args.file)
    except (DocToolError, UnicodeDecodeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    # The file is already written; a console that cannot show the heading must not fail the run.
    stdout = sys.stdout
    if hasattr(stdout, "reconfigure"):
        stdout.reconfigure(errors="replace")
    print(f"added: {heading}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
