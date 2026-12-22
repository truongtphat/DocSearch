"""Global hotkey through ``RegisterHotKey`` (M5-T09). Win32 only; the other systems get a no-op.

This module holds the Win32 constants and calls for the hotkey. The Qt side only passes the raw
native message address to :meth:`HotkeyRegistrar.handle`, which reads the message here. A key
that another program already uses makes :meth:`HotkeyRegistrar.register` return ``False``; it
never raises. The user32 object is injected, so tests fake it and register nothing.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes
from typing import Protocol

from docsearch.common.hotkey_text import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    HotkeySpec,
    format_hotkey,
    parse_hotkey,
)

__all__ = [
    "HOTKEY_ID",
    "MOD_ALT",
    "MOD_CONTROL",
    "MOD_NOREPEAT",
    "SEARCH_KEY",
    "SEARCH_MODIFIERS",
    "VK_F",
    "WM_HOTKEY",
    "HotkeySpec",
    "format_hotkey",
    "parse_hotkey",
]

VK_F = ord("F")
WM_HOTKEY = 0x0312
HOTKEY_ID = 0x0001
# Ctrl+Alt+F: the default shortcut that brings the search window forward.
SEARCH_MODIFIERS = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
SEARCH_KEY = VK_F


class User32(Protocol):
    """The two user32 calls the hotkey needs. Names are the Win32 API names."""

    def RegisterHotKey(  # noqa: N802 - Win32 API name
        self, hwnd: int | None, hotkey_id: int, modifiers: int, vk: int
    ) -> int:
        """Register the hotkey; non-zero on success."""
        ...

    def UnregisterHotKey(self, hwnd: int | None, hotkey_id: int) -> int:  # noqa: N802 - Win32 name
        """Remove the hotkey; non-zero on success."""
        ...


class HotkeyRegistrar(Protocol):
    """Registers one global hotkey and recognises its message."""

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        """Register the hotkey; ``False`` when it is unavailable (for example taken)."""
        ...

    def unregister(self) -> None:
        """Remove the hotkey if it is registered. Safe to call more than once."""
        ...

    def handle(self, message: int) -> bool:
        """Handle a native message at address ``message``; ``True`` when it was the hotkey."""
        ...


def _read_message(address: int) -> tuple[int, int]:
    """The message id and ``wParam`` of the Win32 ``MSG`` structure at ``address``."""
    msg = wintypes.MSG.from_address(address)
    return int(msg.message), int(msg.wParam)


class Win32HotkeyRegistrar:
    """Registers the hotkey on the calling thread's message queue (``hwnd`` is NULL)."""

    def __init__(self, user32: User32, hotkey_id: int = HOTKEY_ID) -> None:
        self._user32 = user32
        self._id = hotkey_id
        self._callback: Callable[[], None] | None = None

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        """Register ``vk`` with ``modifiers``; ``callback`` runs when the hotkey is pressed."""
        self.unregister()
        if not self._user32.RegisterHotKey(None, self._id, modifiers, vk):
            return False
        self._callback = callback
        return True

    def unregister(self) -> None:
        """Remove the hotkey, if this registrar holds it."""
        if self._callback is None:
            return
        self._callback = None
        self._user32.UnregisterHotKey(None, self._id)

    def handle(self, message: int) -> bool:
        """Run the callback for a WM_HOTKEY message of this hotkey; other messages are ignored."""
        if self._callback is None:
            return False
        msg_id, wparam = _read_message(message)
        if msg_id != WM_HOTKEY or wparam != self._id:
            return False
        self._callback()
        return True


class NoHotkeyRegistrar:
    """Used off Windows and in tests that need no hotkey: registration always fails."""

    def register(self, modifiers: int, vk: int, callback: Callable[[], None]) -> bool:
        """Always ``False``: there is no global hotkey here."""
        return False

    def unregister(self) -> None:
        """Nothing to remove."""

    def handle(self, message: int) -> bool:
        """No message is ever the hotkey here."""
        return False


def load_user32() -> User32:  # pragma: no cover - needs Windows
    """The real user32 library with argument and return types declared for 64-bit handles."""
    dll = ctypes.WinDLL("user32", use_last_error=True)
    register = dll.RegisterHotKey
    register.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    register.restype = wintypes.BOOL
    unregister = dll.UnregisterHotKey
    unregister.argtypes = [wintypes.HWND, ctypes.c_int]
    unregister.restype = wintypes.BOOL
    return dll


def default_registrar() -> HotkeyRegistrar:
    """The registrar for the running system: Win32 on Windows, a no-op elsewhere."""
    if sys.platform != "win32":
        return NoHotkeyRegistrar()
    return Win32HotkeyRegistrar(load_user32())
