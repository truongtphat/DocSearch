"""Changing the global shortcut at once (M14-T12): re-register, report a taken key once, restore
the previous working shortcut. A fake registrar records every call in order; no key is taken."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon
from pytestqt.qtbot import QtBot

from docsearch.config.settings import DEFAULT_HOTKEY
from docsearch.domain.status import StatusReport
from docsearch.gui.tray import HOTKEY_TEXT, DesktopTray
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.services.daemon import DaemonState
from tests.gui.search_fakes import english_catalog

CTRL_ALT_F = (0x4003, 0x46)
CTRL_SHIFT_F5 = (0x4006, 0x74)


class RecordingRegistrar:
    """Records ``unregister`` and ``register`` calls in order. ``taken`` lists the keys in use."""

    def __init__(self, taken: set[tuple[int, int]] | None = None) -> None:
        self.taken: set[tuple[int, int]] = taken or set()
        self.calls: list[str] = []
        self.active: tuple[int, int] | None = None

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        self.calls.append(f"register {modifiers:#x} {vk:#x}")
        if (modifiers, vk) in self.taken:
            return False
        self.active = (modifiers, vk)
        return True

    def unregister(self) -> None:
        self.calls.append("unregister")
        self.active = None

    def handle(self, message: int) -> bool:
        return False


class FakeShell:
    """The tray only reads the state here; nothing is asked of the indexer."""

    @property
    def state(self) -> ShellState:
        return ShellState(status=StatusReport(indexed=False), daemon=DaemonState.STOPPED)

    def pause_ocr(self) -> None:
        """Not used by these tests."""

    def resume_ocr(self) -> None:
        """Not used by these tests."""

    def update_now(self) -> None:
        """Not used by these tests."""

    def stop_indexer(self) -> None:
        """Not used by these tests."""


class _Host(QMainWindow):
    """A plain window with the hook the tray calls on the app's main window."""

    def show_search(self) -> None:
        """Nothing to switch in these tests."""


@pytest.fixture(autouse=True)
def _no_system_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))


_CREATED: list[DesktopTray] = []


@pytest.fixture(autouse=True)
def _take_hotkeys_off() -> Iterator[None]:
    """Qt keeps a raw pointer to an installed native filter: take it off before the tray goes."""
    yield
    while _CREATED:
        _CREATED.pop().remove_hotkey()


def _tray(qtbot: QtBot, text: str = "Ctrl+Alt+F") -> tuple[DesktopTray, QMainWindow]:
    window = _Host()
    qtbot.addWidget(window)
    tray = DesktopTray(window, FakeShell(), english_catalog(), hotkey_text=lambda: text)
    _CREATED.append(tray)
    return tray, window


def _app() -> QApplication:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    return app


def test_install_registers_the_saved_text_not_a_fixed_key(qtbot: QtBot) -> None:
    registrar = RecordingRegistrar()

    tray, _window = _tray(qtbot, "Ctrl+Shift+F5")
    installed = tray.install_hotkey(registrar, _app())

    assert installed is True
    assert registrar.active == CTRL_SHIFT_F5


def test_changing_the_shortcut_unregisters_the_old_then_registers_the_new(qtbot: QtBot) -> None:
    registrar = RecordingRegistrar()
    tray, _window = _tray(qtbot)
    tray.install_hotkey(registrar, _app())
    registrar.calls.clear()

    changed = tray.set_hotkey("Ctrl+Shift+F5")

    assert changed is True
    assert registrar.calls == ["unregister", "register 0x4006 0x74"]
    assert registrar.active == CTRL_SHIFT_F5


def test_a_taken_shortcut_is_reported_and_the_previous_one_is_restored(qtbot: QtBot) -> None:
    taken = {CTRL_SHIFT_F5}
    registrar = RecordingRegistrar(taken)
    tray, window = _tray(qtbot)
    tray.install_hotkey(registrar, _app())
    registrar.calls.clear()

    changed = tray.set_hotkey("Ctrl+Shift+F5")

    assert changed is False
    assert registrar.calls == [
        "unregister",
        "register 0x4006 0x74",
        "register 0x4003 0x46",
    ]
    assert registrar.active == CTRL_ALT_F
    assert window.statusBar().currentMessage() == (
        "The shortcut Ctrl+Shift+F5 is used by another program, so it is off."
    )


def test_the_same_taken_text_is_reported_only_once(qtbot: QtBot) -> None:
    registrar = RecordingRegistrar({CTRL_SHIFT_F5})
    tray, window = _tray(qtbot)
    tray.install_hotkey(registrar, _app())
    status = window.statusBar()
    status.clearMessage()

    tray.set_hotkey("Ctrl+Shift+F5")
    status.clearMessage()
    second = tray.set_hotkey("Ctrl+Shift+F5")

    assert second is False
    assert status.currentMessage() == ""


def test_invalid_text_is_reported_and_leaves_the_current_shortcut_alone(qtbot: QtBot) -> None:
    registrar = RecordingRegistrar()
    tray, window = _tray(qtbot)
    tray.install_hotkey(registrar, _app())
    registrar.calls.clear()

    changed = tray.set_hotkey("Shift+F")

    assert changed is False
    assert registrar.calls == []
    assert registrar.active == CTRL_ALT_F
    assert window.statusBar().currentMessage() != ""


def test_an_empty_text_turns_the_shortcut_off(qtbot: QtBot) -> None:
    registrar = RecordingRegistrar()
    tray, _window = _tray(qtbot)
    tray.install_hotkey(registrar, _app())

    assert tray.set_hotkey("") is True
    assert registrar.active is None


def test_a_taken_shortcut_at_start_is_reported_and_a_later_change_still_works(
    qtbot: QtBot,
) -> None:
    registrar = RecordingRegistrar({CTRL_ALT_F})
    tray, _window = _tray(qtbot)
    assert tray.install_hotkey(registrar, _app()) is False
    registrar.taken.clear()

    assert tray.set_hotkey("Ctrl+Shift+F5") is True
    assert registrar.active == CTRL_SHIFT_F5


def test_set_hotkey_before_any_install_returns_false(qtbot: QtBot) -> None:
    assert _tray(qtbot)[0].set_hotkey("Ctrl+Shift+F5") is False


def test_the_tray_default_shortcut_is_the_settings_default() -> None:
    """The tray's default text is the one constant that Settings uses (no second literal)."""
    assert HOTKEY_TEXT == DEFAULT_HOTKEY == "Ctrl+Alt+F"
