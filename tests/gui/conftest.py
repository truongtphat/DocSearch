"""Desktop test fixtures: offscreen Qt, and an app-data folder of its own for every test."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QThreadPool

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


@pytest.fixture(autouse=True)
def drained_thread_pool() -> Iterator[None]:
    """Let the Qt thread pool finish before the next test (M14-T04).

    A pool job started by one test (a view model reading its lists) could still be running
    while pytest-qt processed events in a later test's teardown; Qt then aborted the process.
    """
    yield
    QThreadPool.globalInstance().waitForDone(10_000)
    if QCoreApplication.instance() is not None:
        QCoreApplication.processEvents()
