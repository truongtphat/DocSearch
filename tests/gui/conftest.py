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
GUI_TESTS_DIR = Path(__file__).resolve().parent


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Every test under ``tests/gui`` needs Qt, so it carries the ``gui`` marker (M8-T17).

    Qt tests without the marker ran in the main suite, where their work on the Qt thread pool
    could write to the data folder of a later test. Marking happens before ``-m`` is applied.
    """
    for item in items:
        if GUI_TESTS_DIR in Path(str(item.path)).resolve().parents:
            item.add_marker(pytest.mark.gui)


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the app data folder at ``tmp_path`` so no test touches the real index."""
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    yield data_dir
