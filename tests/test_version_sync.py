"""The app version agrees in its three places in the real repository (D-091).

Loads the harness tool by file path: it lives in a skill folder, not in a package.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import docsearch

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / ".claude" / "skills" / "docsearch-commit" / "scripts" / "version_tool.py"


def load_version_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("version_tool", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_three_version_places_agree() -> None:
    version_tool = load_version_tool()
    version = version_tool.current_version(ROOT)
    assert re.fullmatch(r"\d+\.\d+\.\d+", version) is not None
    assert version_tool.is_consistent(version_tool.read_versions(ROOT))


def test_package_version_matches_the_tool() -> None:
    version_tool = load_version_tool()
    assert docsearch.__version__ == version_tool.current_version(ROOT)
