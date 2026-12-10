"""State harness: show, get, set and history for docs/plan/STATE.md.

Stdlib only, offline. Used by the docsearch-phase and docsearch-resume skills.
Exit codes: 0 ok, 1 unknown key or invalid value.
Only the lines that are set (plus Updated, and the history list) are changed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from collections.abc import Sequence
from pathlib import Path

STAGES = (
    "briefing",
    "ready",
    "implementing",
    "reviewing",
    "fixing",
    "closing",
    "gate",
    "pushing",
    "blocked",
    "milestone-done",
)
LABEL_RE = re.compile(r"^- \*\*(.+?):\*\*(?: (.*))?$")
HISTORY_HEADING = "## Recent history"
HISTORY_KEEP = 5


class StateError(Exception):
    """Unknown key, invalid value or missing file (exit 1)."""


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "CLAUDE.md").is_file():
            return candidate
    return Path.cwd()


def state_path(root: Path) -> Path:
    return root / "docs" / "plan" / "STATE.md"


def load_lines(root: Path) -> list[str]:
    """Split on \\n only, so that joining with \\n restores the file byte for byte."""
    path = state_path(root)
    if not path.is_file():
        raise StateError("docs/plan/STATE.md not found")
    return path.read_bytes().decode("utf-8").split("\n")


def save_lines(root: Path, lines: list[str]) -> None:
    state_path(root).write_bytes("\n".join(lines).encode("utf-8"))


def label_index(lines: list[str], key: str) -> int:
    for idx, line in enumerate(lines):
        match = LABEL_RE.match(line.rstrip("\r"))
        if match is not None and match.group(1) == key:
            return idx
    raise StateError(f"unknown key '{key}'")


def label_value(line: str) -> str:
    match = LABEL_RE.match(line.rstrip("\r"))
    return (match.group(2) or "").strip() if match is not None else ""


def set_value(lines: list[str], key: str, value: str) -> None:
    idx = label_index(lines, key)
    ending = "\r" if lines[idx].endswith("\r") else ""
    lines[idx] = f"- **{key}:**" + (f" {value}" if value else "") + ending


def parse_pairs(pairs: Sequence[str]) -> list[tuple[str, str]]:
    """Validate every Key=value pair before anything is written."""
    parsed: list[tuple[str, str]] = []
    for pair in pairs:
        key, sep, value = pair.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or not key:
            raise StateError(f"expected Key=value, got '{pair}'")
        if key == "Updated":
            raise StateError("Updated is refreshed automatically by set")
        if key == "Stage" and value not in STAGES:
            raise StateError(f"invalid Stage '{value}'; one of: {', '.join(STAGES)}")
        parsed.append((key, value))
    return parsed


def apply_sets(lines: list[str], pairs: Sequence[str], today: str) -> None:
    parsed = parse_pairs(pairs)
    for key, _ in parsed:
        label_index(lines, key)
    for key, value in parsed:
        set_value(lines, key, value)
    set_value(lines, "Updated", today)


def _history_bounds(lines: list[str]) -> tuple[int, int]:
    head = next((i for i, line in enumerate(lines) if line.startswith(HISTORY_HEADING)), None)
    if head is None:
        raise StateError("no 'Recent history' section in STATE.md")
    end = next(
        (i for i in range(head + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )
    return head, end


def insert_history(lines: list[str], text: str, today: str) -> list[str]:
    """Newest entry first under the heading; keep only the last HISTORY_KEEP entries."""
    head, end = _history_bounds(lines)
    bullets = [i for i in range(head + 1, end) if lines[i].startswith("- ")]
    insert_at = bullets[0] if bullets else head + 1
    new = [*lines[:insert_at], f"- {today} – {text}", *lines[insert_at:]]
    _, end = _history_bounds(new)
    kept = [i for i in range(head + 1, end) if new[i].startswith("- ")]
    for idx in reversed(kept[HISTORY_KEEP:]):
        del new[idx]
    return new


def cmd_show(root: Path) -> int:
    print("\n".join(load_lines(root)), end="")
    return 0


def cmd_get(root: Path, key: str) -> int:
    lines = load_lines(root)
    print(label_value(lines[label_index(lines, key)]))
    return 0


def check_text(text: str) -> None:
    """Refuse C1 control characters: an en dash read back through a cp1252 console becomes
    U+0096, which would corrupt STATE.md silently."""
    if any(0x80 <= ord(char) <= 0x9F for char in text):
        raise StateError("value has a control character (U+0080-U+009F); check the encoding")


def cmd_set(root: Path, pairs: Sequence[str]) -> int:
    for pair in pairs:
        check_text(pair)
    lines = load_lines(root)
    apply_sets(lines, pairs, dt.date.today().isoformat())
    save_lines(root, lines)
    print(f"set {len(pairs)} key(s); Updated refreshed")
    return 0


def cmd_history(root: Path, text: str) -> int:
    clean = text.strip()
    if not clean or "\n" in clean:
        raise StateError("history needs one line of text")
    check_text(clean)
    lines = load_lines(root)
    save_lines(root, insert_history(lines, clean, dt.date.today().isoformat()))
    print("history entry added")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="state_tool", description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root(), help="repo root")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="print STATE.md")
    get = sub.add_parser("get", help="print the value of one key")
    get.add_argument("key", help="bold label, for example Stage")
    setter = sub.add_parser("set", help="set one or more Key=value pairs")
    setter.add_argument("pairs", nargs="+", metavar="Key=value")
    history = sub.add_parser("history", help="add a line to Recent history")
    history.add_argument("text")
    return parser


def dispatch(args: argparse.Namespace) -> int:
    root: Path = args.root
    if args.command == "show":
        return cmd_show(root)
    if args.command == "get":
        return cmd_get(root, args.key)
    if args.command == "set":
        return cmd_set(root, args.pairs)
    return cmd_history(root, args.text)


def use_utf8_output() -> None:
    """Print UTF-8 whatever the console code page, so ``get`` output can go back into ``set``."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 1
    try:
        return dispatch(args)
    except StateError as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
