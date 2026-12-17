"""CLI test fixtures shared by ``tests/unit/cli`` and ``tests/cli`` (M13-T09).

Every test runs with its own app-data folder, never the real one, and with no config override.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.common.paths import ENV_DATA_DIR

ENV_CONFIG = "DOCSEARCH_CONFIG"


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the app data folder at ``tmp_path`` and clear any config override."""
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    yield data_dir


@pytest.fixture
def runner() -> CliRunner:
    """A Typer test runner that keeps stdout and stderr apart."""
    return CliRunner()
