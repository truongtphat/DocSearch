"""Lint-style test (M5-T02): view code must take its visible text from the catalog.

The AST scan flags a string literal (or f-string) passed as the first argument to a Qt call that
shows text, unless the argument is a catalog call (``catalog.t(...)`` or ``self._t(...)``).
Empty strings are allowed. Nothing in ``ALLOWED`` is needed yet; add an entry only with a reason.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "docsearch" / "gui"
VIEW_DIRS = (SRC / "views", SRC / "widgets")
# Qt constructors and setters that show user-visible text.
TEXT_CALLS = frozenset({"QLabel", "QPushButton", "QAction"})
TEXT_SETTERS = frozenset({"setText", "setWindowTitle", "setToolTip", "setPlaceholderText"})
CATALOG_METHODS = frozenset({"t", "_t"})
# Literal strings that may be passed to the calls above. Each entry needs a reason here.
ALLOWED: frozenset[str] = frozenset()


def _callee_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _is_catalog_call(node: ast.expr) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in CATALOG_METHODS
    )


def _literal_text(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "<f-string>"
    return None


def find_hardcoded_strings(source: str, filename: str = "<source>") -> list[str]:
    """Describe every hard-coded text passed to a text-showing Qt call in ``source``."""
    problems: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        name = _callee_name(node.func)
        if name not in TEXT_CALLS | TEXT_SETTERS or _is_catalog_call(node.args[0]):
            continue
        text = _literal_text(node.args[0])
        if text is None or text == "" or text in ALLOWED:
            continue
        problems.append(f"{filename}:{node.lineno}: hard-coded UI text passed to {name}()")
    return problems


def _view_files() -> list[Path]:
    return sorted(path for folder in VIEW_DIRS if folder.is_dir() for path in folder.glob("*.py"))


def test_view_files_are_found() -> None:
    assert _view_files(), "no view modules to scan"


def test_no_hardcoded_ui_strings() -> None:
    problems: list[str] = []
    for path in _view_files():
        source = path.read_text(encoding="utf-8")
        problems.extend(find_hardcoded_strings(source, path.name))
    assert problems == []


@pytest.mark.parametrize(
    "source",
    [
        'QLabel("Hello")',
        'window.setWindowTitle("Title")',
        'button.setToolTip(f"Open {name}")',
        'QAction("Quit", parent)',
    ],
)
def test_lint_rejects_a_hardcoded_string(source: str, tmp_path: Path) -> None:
    sample = tmp_path / "sample_view.py"
    sample.write_text(f"from x import *\n{source}\n", encoding="utf-8")
    problems = find_hardcoded_strings(sample.read_text(encoding="utf-8"), sample.name)
    assert len(problems) == 1
    assert "sample_view.py:2" in problems[0]


@pytest.mark.parametrize(
    "source",
    [
        'QLabel(catalog.t("app.title"))',
        'self._label.setText(self._t("status.line"))',
        'label.setText("")',
        "QLabel(text_from_model)",
    ],
)
def test_lint_accepts_catalog_calls_and_variables(source: str) -> None:
    assert find_hardcoded_strings(f"{source}\n") == []
