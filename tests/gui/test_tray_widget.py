"""Tray widgets (M5-T09) with no system tray: the app must degrade, never crash. Offscreen Qt.

``isSystemTrayAvailable`` is patched to ``False`` so the result does not depend on the machine.
The hotkey registrar is a fake, so no global key is taken in these tests.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QByteArray
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon
from pytestqt.qtbot import QtBot

from docsearch.domain.status import StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.tray import DesktopTray, NativeHotkeyFilter
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.platform.hotkey import SEARCH_KEY, SEARCH_MODIFIERS
from docsearch.services.daemon import DaemonState
from tests.gui.search_fakes import english_catalog


class FakeShell:
    """Records what the tray asks of the indexer."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    @property
    def state(self) -> ShellState:
        return ShellState(status=StatusReport(indexed=False), daemon=DaemonState.STOPPED)

    def pause_ocr(self) -> None:
        self.calls.append("pause")

    def resume_ocr(self) -> None:
        self.calls.append("resume")

    def update_now(self) -> None:
        self.calls.append("update")

    def stop_indexer(self) -> None:
        self.calls.append("stop")


class FakeRegistrar:
    """Records the registration. ``accept`` decides whether the key is free."""

    def __init__(self, *, accept: bool, handled: bool = False) -> None:
        self.accept = accept
        self.handled = handled
        self.registered: list[tuple[int, int]] = []
        self.handled_messages: list[int] = []

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        self.registered.append((modifiers, vk))
        return self.accept

    def unregister(self) -> None:
        pass

    def handle(self, message: int) -> bool:
        self.handled_messages.append(message)
        return self.handled


@pytest.fixture
def no_system_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))


@pytest.fixture
def system_tray(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    before = QApplication.quitOnLastWindowClosed()
    yield
    QApplication.setQuitOnLastWindowClosed(before)


class _Host(QMainWindow):
    """A plain window with the hook the tray calls on the app's main window (``show_search``)."""

    def __init__(self) -> None:
        super().__init__()
        self.search_shown = 0

    def show_search(self) -> None:
        """Count the calls; the app's window also switches to the Search tab."""
        self.search_shown += 1


def _window(qtbot: QtBot) -> _Host:
    window = _Host()
    qtbot.addWidget(window)
    return window


_CREATED: list[DesktopTray] = []


@pytest.fixture(autouse=True)
def _remove_hotkey_filters() -> Iterator[None]:
    """Qt keeps a raw pointer to an installed native filter: take it off before the tray goes."""
    yield
    while _CREATED:
        _CREATED.pop().remove_hotkey()


def _tray(window: _Host, catalog: Catalog | None = None) -> DesktopTray:
    tray = DesktopTray(window, FakeShell(), catalog or english_catalog())
    _CREATED.append(tray)
    return tray


def test_without_a_system_tray_nothing_is_built_and_notifications_are_dropped(
    qtbot: QtBot, no_system_tray: None
) -> None:
    tray = _tray(_window(qtbot))

    tray.notify("DocSearch", "Update finished: 1 new, 0 changed, 0 deleted")

    assert tray.available is False


def test_closing_the_window_quits_as_before_when_there_is_no_tray(
    qtbot: QtBot, no_system_tray: None
) -> None:
    window = _window(qtbot)
    _tray(window)
    window.show()

    window.close()

    assert not window.isVisible()


def test_a_taken_hotkey_is_reported_in_the_status_bar_and_the_app_goes_on(
    qtbot: QtBot, no_system_tray: None
) -> None:
    window = _window(qtbot)
    registrar = FakeRegistrar(accept=False)
    catalog = english_catalog()

    installed = _tray(window, catalog).install_hotkey(registrar, _app())

    assert installed is False
    assert registrar.registered == [(SEARCH_MODIFIERS, SEARCH_KEY)]
    assert window.statusBar().currentMessage() == (
        "The shortcut Ctrl+Alt+F is used by another program, so it is off."
    )


def test_the_hotkey_is_registered_as_ctrl_alt_f(qtbot: QtBot, no_system_tray: None) -> None:
    window = _window(qtbot)
    registrar = FakeRegistrar(accept=True)

    installed = _tray(window).install_hotkey(registrar, _app())

    assert installed is True
    assert registrar.registered == [(0x4003, 0x46)]
    assert window.statusBar().currentMessage() == ""


def test_show_window_brings_a_hidden_window_forward(qtbot: QtBot, no_system_tray: None) -> None:
    window = _window(qtbot)
    tray = _tray(window)
    window.hide()

    tray.show_window()

    assert window.isVisible()


def test_show_window_shows_the_search_tab(qtbot: QtBot, no_system_tray: None) -> None:
    window = _window(qtbot)
    tray = _tray(window)

    tray.show_window()

    assert window.search_shown == 1


def test_the_native_filter_hands_windows_messages_to_the_registrar() -> None:
    registrar = FakeRegistrar(accept=True, handled=True)
    native = NativeHotkeyFilter(registrar)

    result = native.nativeEventFilter(QByteArray(b"windows_generic_MSG"), 4321)

    assert result == (True, 0)
    assert registrar.handled_messages == [4321]


def test_the_native_filter_ignores_other_platforms_messages() -> None:
    registrar = FakeRegistrar(accept=True, handled=True)
    native = NativeHotkeyFilter(registrar)

    result = native.nativeEventFilter(QByteArray(b"xcb_generic_event_t"), 4321)

    assert result == (False, 0)
    assert registrar.handled_messages == []


def _app() -> QApplication:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    return app


def test_a_language_change_without_a_tray_is_harmless(qtbot: QtBot, no_system_tray: None) -> None:
    catalog = english_catalog()
    _tray(_window(qtbot), catalog)

    catalog.set_language("vi")

    assert catalog.t("tray.open") == "Mở DocSearch"


def test_with_a_tray_closing_the_window_hides_it_and_the_tray_brings_it_back(
    qtbot: QtBot, system_tray: None
) -> None:
    window = _window(qtbot)
    tray = _tray(window)
    window.show()
    assert tray.available

    window.close()

    assert window.isHidden()
    tray.show_window()
    assert window.isVisible()
