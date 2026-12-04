"""Desktop test fixtures: offscreen Qt, and an app-data folder of its own for every test."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.common.paths import ENV_DATA_DIR

# Must be set before the first QApplication is created (pytest-qt creates it lazily).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ENV_CONFIG = "DOCSEARCH_CONFIG"


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the app data folder at ``tmp_path`` so no test touches the real index."""
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    yield data_dir
