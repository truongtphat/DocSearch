"""The packaged programs call ``multiprocessing.freeze_support()`` before anything else runs.

The OCR workers are spawned processes. In a PyInstaller build a spawned child re-runs the
program's executable with ``--multiprocessing-fork``; without ``freeze_support`` the command
line rejects that option and no scanned page is ever read.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

BUILD = Path(__file__).resolve().parents[1] / "build"
ENTRY_FILES = ("entry_cli.py", "entry_gui.py")


def _main_block(tree: ast.Module) -> ast.If:
    for node in tree.body:
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            return node
    raise AssertionError("no `if __name__ == '__main__':` block")


@pytest.mark.parametrize("name", ENTRY_FILES)
def test_entry_point_calls_freeze_support_first(name: str) -> None:
    tree = ast.parse((BUILD / name).read_text(encoding="utf-8"))
    first = _main_block(tree).body[0]
    assert ast.unparse(first) == "multiprocessing.freeze_support()"
