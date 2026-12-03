"""Offline guarantee and library confinement checks (M0-T05).

Static part: every Python file in the product packages and skill harness scripts is parsed
with ``ast`` (never imported) and its imports are checked. Runtime part: the autouse guard in
``tests/conftest.py`` blocks external connections for the whole test session.
"""

from __future__ import annotations

import ast
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests._guards import NetworkBlockedError

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
PRODUCT_PACKAGES = ("docsearch", "docsearch_testkit")
DYNAMIC_IMPORT_CALLS = frozenset({"import_module", "__import__"})

NETWORK_MODULES = frozenset(
    {
        "socket",
        "ssl",
        "http",
        "urllib",
        "urllib3",
        "ftplib",
        "smtplib",
        "poplib",
        "imaplib",
        "telnetlib",
        "xmlrpc",
        "socketserver",
        "requests",
        "httpx",
        "aiohttp",
        "websocket",
        "websockets",
        "asyncio",  # asyncio pulls in sockets; we never need it
    }
)

# top-level module -> allowed package prefixes (src/docsearch only)
CONFINED: dict[str, tuple[str, ...]] = {
    "fitz": ("docsearch.extractors", "docsearch.ocr"),
    "pymupdf": ("docsearch.extractors", "docsearch.ocr"),
    "sqlite3": ("docsearch.index",),
    "win32com": ("docsearch.platform",),
    "win32api": ("docsearch.platform",),
    "pywintypes": ("docsearch.platform",),
    "pythoncom": ("docsearch.platform",),
    "PySide6": ("docsearch.gui",),
    "typer": ("docsearch.cli",),
}


def _module_name(path: Path) -> str:
    """Dotted module name of a file under ``src``."""
    parts = list(path.relative_to(SRC).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def iter_python_files() -> Iterator[tuple[str, Path]]:
    """Yield (name, path) for product code, testkit and skill harness scripts."""
    for package in PRODUCT_PACKAGES:
        for path in sorted((SRC / package).rglob("*.py")):
            yield _module_name(path), path
    for path in sorted((REPO / ".claude" / "skills").glob("*/scripts/*.py")):
        yield f"skill:{path.parent.parent.name}/{path.name}", path


def _top_level(dotted: str) -> str:
    return dotted.split(".", 1)[0]


def _called_name(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _dynamic_import_target(call: ast.Call) -> str | None:
    """Module named by a literal ``import_module("x.y")`` / ``__import__("x")`` call."""
    if _called_name(call) not in DYNAMIC_IMPORT_CALLS or not call.args:
        return None
    first = call.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        if first.value.startswith("."):
            return None  # relative import: stays inside the package
        return _top_level(first.value)
    return None


def _node_modules(node: ast.AST) -> set[str]:
    if isinstance(node, ast.Import):
        return {_top_level(alias.name) for alias in node.names}
    if isinstance(node, ast.ImportFrom):
        if node.level > 0 or node.module is None:
            return set()  # relative import
        return {_top_level(node.module)}
    if isinstance(node, ast.Call):
        target = _dynamic_import_target(node)
        return {target} if target is not None else set()
    return set()


def imported_modules(path: Path) -> set[str]:
    """Top-level names of every module the file imports (parsed, never executed)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        found |= _node_modules(node)
    return found


ALL_FILES = list(iter_python_files())
PRODUCT_FILES = [(name, path) for name, path in ALL_FILES if name.startswith("docsearch.")]


@pytest.mark.parametrize(("name", "path"), ALL_FILES, ids=[name for name, _ in ALL_FILES])
def test_no_network_imports(name: str, path: Path) -> None:
    banned = imported_modules(path) & NETWORK_MODULES
    assert not banned, f"{name} ({path}) imports network module(s): {sorted(banned)}"


@pytest.mark.parametrize(("name", "path"), PRODUCT_FILES, ids=[name for name, _ in PRODUCT_FILES])
def test_confined_libraries(name: str, path: Path) -> None:
    violations = []
    for module in sorted(imported_modules(path) & CONFINED.keys()):
        allowed = CONFINED[module]
        if not any(name == prefix or name.startswith(prefix + ".") for prefix in allowed):
            violations.append(f"{module} (allowed only in {', '.join(allowed)})")
    assert not violations, f"{name} ({path}) imports confined library: {'; '.join(violations)}"


def test_scanner_detects_violations(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        "import socket\n"
        "from urllib.request import urlopen\n"
        "import importlib\n"
        'importlib.import_module("http.client")\n',
        encoding="utf-8",
    )
    found = imported_modules(sample)
    assert {"socket", "urllib", "http"} <= found


def test_scanner_follows_import_rules(tmp_path: Path) -> None:
    sample = tmp_path / "rules.py"
    sample.write_text(
        "from . import sibling\n"
        "from .local import thing\n"
        "import xml.etree.ElementTree as ET\n"
        "from sqlite3 import connect\n"
        "__import__('json.decoder')\n",
        encoding="utf-8",
    )
    found = imported_modules(sample)
    assert found == {"xml", "sqlite3", "json"}


def test_network_guard_blocks_external() -> None:
    with pytest.raises(NetworkBlockedError):
        socket.create_connection(("example.com", 80), timeout=1)


def test_network_guard_allows_loopback_listener() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
            assert client.getpeername()[1] == port
