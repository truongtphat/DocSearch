"""Version harness: show, check and bump the app version in its three places (D-091).

The places are pyproject.toml ([project] table), src/docsearch/__init__.py and
build/installer.iss. Usage:
  version_tool.py show                       print the version (e.g. 0.1.0)
  version_tool.py check                      OK version X.Y.Z, or FAIL + one line per file
  version_tool.py bump {major,minor,patch}   print "old -> new" and rewrite the three files
  version_tool.py bump <part> --dry-run      print "old -> new", write nothing
Options: --root REPO (default: the repo that contains this script).
Exit codes: 0 ok, 1 check or bump failed, 2 usage error.
Stdlib only. Files are read and written as bytes, so line endings and all other bytes stay.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Final

PYPROJECT: Final = "pyproject.toml"
PROJECT_TABLE_RE: Final = re.compile(r"^\[project\][ \t]*\r?$", re.M)
TABLE_HEADER_RE: Final = re.compile(r"^\[", re.M)
VERSION_FILES: Final = (
    (PYPROJECT, re.compile(r'^version = "(?P<v>[^"]+)"\r?$', re.M)),
    ("src/docsearch/__init__.py", re.compile(r'^__version__ = "(?P<v>[^"]+)"\r?$', re.M)),
    ("build/installer.iss", re.compile(r'^#define MyAppVersion "(?P<v>[^"]+)"\r?$', re.M)),
)
VERSION_PATHS: Final = tuple(path for path, _ in VERSION_FILES)
SEMVER: Final = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
PARTS: Final = ("major", "minor", "patch")


class VersionError(Exception):
    """The versions cannot be read, disagree or are not semantic versions."""


def default_root() -> Path:
    """Repo root: the first ancestor of this script that contains CLAUDE.md."""
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "CLAUDE.md").is_file():
            return candidate
    return Path.cwd()


def _scope(rel: str, text: str) -> tuple[int, int]:
    """Span searched for the version line; pyproject only inside its [project] table."""
    if rel != PYPROJECT:
        return 0, len(text)
    head = PROJECT_TABLE_RE.search(text)
    if head is None:
        return 0, 0
    following = TABLE_HEADER_RE.search(text, head.end())
    return head.end(), following.start() if following is not None else len(text)


def _locate(root: Path, rel: str, pattern: re.Pattern[str]) -> tuple[str, re.Match[str]]:
    """Text of one version file and its single version line match."""
    path = root / rel
    if not path.is_file():
        raise VersionError(f"{rel}: file not found")
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VersionError(f"{rel}: not UTF-8") from exc
    start, end = _scope(rel, text)
    found = list(pattern.finditer(text, start, end))
    if len(found) != 1:
        raise VersionError(f"{rel}: expected one version line, found {len(found)}")
    return text, found[0]


def read_versions(root: Path) -> dict[str, str]:
    """Path -> version for each of the three places."""
    versions: dict[str, str] = {}
    for rel, pattern in VERSION_FILES:
        _, match = _locate(root, rel, pattern)
        versions[rel] = match.group("v")
    return versions


def is_consistent(versions: dict[str, str]) -> bool:
    values = set(versions.values())
    return len(values) == 1 and all(SEMVER.fullmatch(v) is not None for v in values)


def _listing(versions: dict[str, str]) -> str:
    return ", ".join(f"{path} {value}" for path, value in versions.items())


def current_version(root: Path) -> str:
    """The one version all three places share; VersionError lists each value otherwise."""
    versions = read_versions(root)
    if not is_consistent(versions):
        raise VersionError("versions differ or are invalid: " + _listing(versions))
    return next(iter(versions.values()))


def next_version(version: str, part: str) -> str:
    if SEMVER.fullmatch(version) is None:
        raise VersionError(f"not a semantic version: {version}")
    major, minor, patch = (int(p) for p in version.split("."))
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise VersionError(f"unknown part '{part}'; use one of: " + ", ".join(PARTS))


def plan_bump(root: Path, part: str) -> tuple[str, str]:
    """(old, new) without writing anything."""
    old = current_version(root)
    return old, next_version(old, part)


def bump(root: Path, part: str) -> tuple[str, str]:
    """Rewrite exactly the version value in each file; all files are read before any write."""
    old, new = plan_bump(root, part)
    rewrites: list[tuple[Path, bytes]] = []
    for rel, pattern in VERSION_FILES:
        text, match = _locate(root, rel, pattern)
        start, end = match.span("v")
        rewrites.append(((root / rel), (text[:start] + new + text[end:]).encode("utf-8")))
    for path, data in rewrites:
        path.write_bytes(data)
    return old, new


def part_for_type(commit_type: str) -> str | None:
    """Commit type -> version part (D-091): feat minor, fix patch, others none."""
    if commit_type == "feat":
        return "minor"
    if commit_type == "fix":
        return "patch"
    return None


def cmd_check(root: Path) -> int:
    versions = read_versions(root)
    if not is_consistent(versions):
        print("FAIL versions differ or are invalid")
        for path, value in versions.items():
            print(f"{path} {value}")
        return 1
    print(f"OK version {next(iter(versions.values()))}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="version_tool",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--root", type=Path, default=default_root(), help="repo root")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="print the version")
    sub.add_parser("check", help="verify that the three places agree")
    bump_cmd = sub.add_parser("bump", help="raise the version in the three places")
    bump_cmd.add_argument("part", choices=PARTS)
    bump_cmd.add_argument("--dry-run", action="store_true", help="print only; write nothing")
    return parser


def dispatch(args: argparse.Namespace) -> int:
    root: Path = args.root
    if args.command == "show":
        print(current_version(root))
        return 0
    if args.command == "check":
        return cmd_check(root)
    if args.dry_run:
        old, new = plan_bump(root, args.part)
    else:
        old, new = bump(root, args.part)
    print(f"{old} -> {new}")
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 0
    try:
        return dispatch(args)
    except VersionError as exc:
        print(f"FAIL {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
