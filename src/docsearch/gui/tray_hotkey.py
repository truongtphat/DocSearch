"""The global shortcut that shows the search window (M5-T09; changed at once since M14-T12).

Qt delivers every Windows message to :class:`NativeHotkeyFilter`, which passes the raw message to
the hotkey registrar in ``platform/``. The registrar decides whether the message is its own
shortcut and runs its callback. Other messages are never swallowed.

:class:`TrayHotkey` owns the registration: it registers the shortcut, re-registers it when the
setting changes, and puts the previous one back when the new one is taken. It installs the native
filter once, and only after a shortcut was registered, because Qt keeps a raw pointer to an
installed filter (see ``DesktopTray.remove_hotkey``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QAbstractNativeEventFilter
from PySide6.QtWidgets import QApplication

from docsearch.common.hotkey_text import HotkeySpec, parse_hotkey
from docsearch.platform.hotkey import HotkeyRegistrar

WINDOWS_MESSAGE_TYPES = (b"windows_generic_MSG", b"windows_dispatcher_MSG")


class NativeHotkeyFilter(QAbstractNativeEventFilter):
    """Passes every Windows message to the registrar; the hotkey's own message runs its callback."""

    def __init__(self, registrar: HotkeyRegistrar) -> None:
        super().__init__()
        self._registrar = registrar

    def nativeEventFilter(  # noqa: N802 - Qt name
        self,
        eventType: Any,  # noqa: N803 - Qt parameter name
        message: Any,
    ) -> tuple[bool, int]:
        """Let the registrar decide whether ``message`` is the hotkey; never swallow others."""
        if bytes(eventType) not in WINDOWS_MESSAGE_TYPES:
            return False, 0
        return self._registrar.handle(int(message)), 0


class TrayHotkey:
    """Registers the shortcut text and keeps the registration in step with the setting."""

    def __init__(
        self,
        registrar: HotkeyRegistrar,
        app: QApplication,
        on_press: Callable[[], None],
        report_taken: Callable[[str], None],
    ) -> None:
        self._registrar = registrar
        self._app = app
        self._on_press = on_press
        self._report_taken = report_taken
        self._spec: HotkeySpec | None = None
        self._native: NativeHotkeyFilter | None = None
        self._reported: str | None = None

    @property
    def spec(self) -> HotkeySpec | None:
        """The shortcut that is registered now, or None when there is none."""
        return self._spec

    def set(self, text: str) -> bool:
        """Make ``text`` the shortcut. True when it is registered (or ``text`` is empty: none).

        Invalid or taken text is reported once (the same text again is not reported twice) and
        the previous working shortcut is registered again. An invalid text leaves it untouched.
        """
        if not text:
            self._unregister()
            return True
        spec = parse_hotkey(text)
        if spec is None:
            self._report_once(text)
            return False
        previous = self._spec
        self._unregister()
        if self._registrar.register(spec.modifiers, spec.vk, self._on_press):
            self._spec = spec
            self._reported = None
            self._ensure_filter()
            return True
        self._spec = self._restore(previous)
        self._report_once(text)
        return False

    def remove(self) -> None:
        """Unregister the shortcut and take the native filter off the application."""
        self._unregister()
        self._remove_filter()

    def _restore(self, previous: HotkeySpec | None) -> HotkeySpec | None:
        """Register ``previous`` again after a failed change; the spec it left in place or None."""
        if previous is None:
            return None
        if self._registrar.register(previous.modifiers, previous.vk, self._on_press):
            return previous
        return None

    def _unregister(self) -> None:
        self._registrar.unregister()
        self._spec = None

    def _report_once(self, text: str) -> None:
        if text == self._reported:
            return
        self._reported = text
        self._report_taken(text)

    def _ensure_filter(self) -> None:
        if self._native is None:
            self._native = NativeHotkeyFilter(self._registrar)
            self._app.installNativeEventFilter(self._native)

    def _remove_filter(self) -> None:
        if self._native is not None:
            self._app.removeNativeEventFilter(self._native)
        self._native = None
