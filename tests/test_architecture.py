"""Package skeleton checks: every layer package exists, is documented, and nothing stray."""

from __future__ import annotations

import importlib
import pkgutil

import pytest

import docsearch

EXPECTED_PACKAGES = frozenset(
    {
        "common",
        "domain",
        "config",
        "text",
        "scanning",
        "extractors",
        "ocr",
        "index",
        "search",
        "jobs",
        "platform",
        "accuracy",
        "archives",
        "invoices",
        "fields",
        "agent_tools",
        "mcp",
        "services",
        "cli",
        "gui",
    }
)


@pytest.mark.parametrize("package", sorted(EXPECTED_PACKAGES))
def test_all_packages_importable(package: str) -> None:
    module = importlib.import_module(f"docsearch.{package}")
    assert module.__doc__ is not None
    assert module.__doc__.strip() != ""


def test_testkit_package_importable() -> None:
    module = importlib.import_module("docsearch_testkit")
    assert module.__doc__ is not None
    assert "never packaged" in module.__doc__.lower()


def test_expected_package_set() -> None:
    found = {name for _, name, is_pkg in pkgutil.iter_modules(docsearch.__path__) if is_pkg}
    assert found == EXPECTED_PACKAGES
