"""Guard: every helper program the app starts runs without a console window (M13-T25, D-102).

Static part: every product ``.py`` file is parsed with ``ast`` (never imported). A call to
``subprocess.run``, ``Popen``, ``call``, ``check_call`` or ``check_output`` must pass a
``creationflags=`` keyword, so that a console program started from the windowed app gets no
window. The only exceptions are GUI programs started on purpose, listed in ``EXEMPT``.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

from docsearch.common.subprocess_flags import NO_WINDOW

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "src" / "docsearch"
START_CALLS = frozenset({"run", "Popen", "call", "check_call", "check_output"})
FLAG_KEYWORD = "creationflags"

# (path under src/, enclosing function) -> reason the call may run without the flag.
EXEMPT: dict[tuple[str, str], str] = {
    (
        "docsearch/platform/opener.py",
        "_spawn",
    ): "starts the PDF viewer or Explorer on purpose: a GUI program, no console",
    (
        "docsearch/platform/opener.py",
        "_spawn_command",
    ): "starts the Explorer or shell command line on purpose: a GUI program, no console",
}


class _StartCallFinder(ast.NodeVisitor):
    """Collects subprocess start calls that have no ``creationflags`` keyword."""

    def __init__(self) -> None:
        self._owners: list[str] = []
        self.findings: list[tuple[str, int]] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._owners.append(node.name)
        self.generic_visit(node)
        self._owners.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._owners.append(node.name)
        self.generic_visit(node)
        self._owners.pop()

    def visit_Call(self, node: ast.Call) -> None:
        if _is_subprocess_start(node) and not _has_flag(node):
            owner = self._owners[-1] if self._owners else "<module>"
            self.findings.append((owner, node.lineno))
        self.generic_visit(node)


def _is_subprocess_start(node: ast.Call) -> bool:
    func = node.func
    return (
        isinstance(func, ast.Attribute)
        and func.attr in START_CALLS
        and isinstance(func.value, ast.Name)
        and func.value.id == "subprocess"
    )


def _has_flag(node: ast.Call) -> bool:
    return any(keyword.arg == FLAG_KEYWORD for keyword in node.keywords)


def find_unflagged_calls(source: str) -> list[tuple[str, int]]:
    """``(enclosing function, line)`` of each subprocess start call without ``creationflags``."""
    finder = _StartCallFinder()
    finder.visit(ast.parse(source))
    return finder.findings


def _product_files() -> Iterator[tuple[str, Path]]:
    """``(path relative to src/, path)`` for every product module."""
    for path in sorted(PACKAGE.rglob("*.py")):
        yield path.relative_to(REPO / "src").as_posix(), path


def test_no_window_is_the_windows_flag_or_zero() -> None:
    if sys.platform == "win32":
        assert NO_WINDOW == subprocess.CREATE_NO_WINDOW
    else:
        assert NO_WINDOW == 0


def test_every_subprocess_call_hides_the_window() -> None:
    violations: list[str] = []
    for relative, path in _product_files():
        source = path.read_text(encoding="utf-8")
        for owner, line in find_unflagged_calls(source):
            if (relative, owner) not in EXEMPT:
                violations.append(f"{relative}:{line} (in {owner})")
    assert not violations, "subprocess call without creationflags: " + ", ".join(violations)


def test_the_guard_catches_a_call_without_the_flag() -> None:
    bare = "import subprocess\nsubprocess.run(['x'])\n"
    flagged = "import subprocess\nsubprocess.run(['x'], creationflags=0)\n"
    assert len(find_unflagged_calls(bare)) == 1
    assert find_unflagged_calls(flagged) == []
