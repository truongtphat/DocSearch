"""Desktop test fixtures: offscreen Qt, and an app-data folder of its own for every test."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget, QWizard
from pytestqt.qtbot import QtBot
from shiboken6 import isValid

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS, ThemeController
from docsearch.gui.theme.tokens import Tokens, active_tokens, set_active_tokens
from tests.gui.leftover_timers import stop_leftover_timers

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


class PrivateClipboard:
    """An in-memory stand-in for the text part of ``QClipboard``."""

    def __init__(self) -> None:
        self._text = ""

    def setText(self, text: str) -> None:  # noqa: N802 - Qt name
        """Keep ``text`` as the clipboard content."""
        self._text = text

    def text(self) -> str:
        """The text set last; empty at the start of every test."""
        return self._text


@pytest.fixture(autouse=True)
def private_clipboard(monkeypatch: pytest.MonkeyPatch) -> PrivateClipboard:
    """A clipboard of its own for every test (M14-T16).

    On Windows the offscreen platform still uses the real clipboard: a test failed whenever
    another program held it, and every run overwrote what the user had copied.
    """
    clipboard = PrivateClipboard()
    monkeypatch.setattr(QGuiApplication, "clipboard", lambda: clipboard)
    return clipboard


@pytest.fixture
def qtbot(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> Iterator[QtBot]:
    """The pytest-qt ``qtbot``, holding every added widget until it was closed (M14-T14).

    pytest-qt keeps only weak references, and paints once more after the test function returned.
    A page nothing else holds is garbage by then; when Python collected it during that paint, the
    page was deleted while it drew itself and the whole run crashed.
    """
    held: list[QWidget] = []
    add = qtbot.addWidget

    def add_and_hold(widget: QWidget, **kwargs: Any) -> None:
        held.append(widget)
        add(widget, **kwargs)

    monkeypatch.setattr(qtbot, "addWidget", add_and_hold)
    yield qtbot
    held.clear()


def _parentless_windows() -> list[QWidget]:
    if QApplication.instance() is None:
        return []
    return [w for w in QApplication.topLevelWidgets() if w.parent() is None]


@pytest.fixture(autouse=True)
def no_window_left() -> Iterator[None]:
    """Delete the windows a test left behind, with all their children, before the next test.

    pytest-qt only closes them. Ten thousand widgets were alive after 50 tests, and Qt styles all
    of them again at every theme change: a test of 1 s took 40 s late in a run. Windows that were
    there before the test (a fixture of the module) stay.
    """
    before = _parentless_windows()
    yield
    for widget in _parentless_windows():
        # Deleting one window may delete another one that belongs to it.
        if isValid(widget) and not any(widget is kept for kept in before):
            widget.deleteLater()
            QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def drained_thread_pool(no_window_left: None) -> Iterator[None]:
    """Let the Qt thread pool finish before the next test (M14-T04).

    A pool job started by one test (a view model reading its lists) could still be running
    while pytest-qt processed events in a later test's teardown; Qt then aborted the process.
    It asks for ``no_window_left`` so that windows are deleted after their work has ended.
    """
    yield
    stop_leftover_timers()  # or a window still alive would queue new work during later tests
    QThreadPool.globalInstance().waitForDone(10_000)
    if QCoreApplication.instance() is not None:
        QCoreApplication.processEvents()


@pytest.fixture(autouse=True)
def no_wizard_left() -> Iterator[None]:
    """Delete every QWizard a test left behind, before the next test (M14-T12).

    A live QWizard when the theme is applied again is an access violation in Qt, so the wizard
    tests of one file crashed the run of the next. Deleting now, and delivering the deletion at
    once, keeps the wizards of one test out of the next.
    """
    yield
    if QApplication.instance() is None:
        return
    for widget in QApplication.allWidgets():
        if isinstance(widget, QWizard):
            widget.deleteLater()
            QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def theme_restored() -> Iterator[None]:
    """Put the active theme back after each test (M14-T12).

    A test that starts the real theme (the smoke test does) follows Windows dark mode, and the
    tokens it leaves behind would change the colours of the tests that run after it.
    """
    tokens = active_tokens()
    yield
    set_active_tokens(tokens)


THEME_TOKENS_BY_NAME = {"light": LIGHT_TOKENS, "dark": DARK_TOKENS}


@pytest.fixture(name="theme_tokens", params=["light", "dark"])
def theme_tokens(request: pytest.FixtureRequest) -> Iterator[Tokens]:
    """The app styled in one theme (the controller applies the stylesheet and the tokens)."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    sheet = app.styleSheet()
    controller = ThemeController(app, None, request.param, lambda: "light")
    try:
        yield THEME_TOKENS_BY_NAME[request.param]
    finally:
        controller.deleteLater()
        set_active_tokens(LIGHT_TOKENS)
        app.setStyleSheet(sheet)
