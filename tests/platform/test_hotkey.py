"""Global hotkey (M5-T09): Win32 constants, register and unregister calls, message handling.

The user32 object is a fake that records every call, so no hotkey is registered in these tests.
The ``windows``-marked tests at the end make the real calls on this machine.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from ctypes import wintypes

import pytest

from docsearch.platform import hotkey
from docsearch.platform.hotkey import (
    HOTKEY_ID,
    SEARCH_KEY,
    SEARCH_MODIFIERS,
    WM_HOTKEY,
    NoHotkeyRegistrar,
    Win32HotkeyRegistrar,
)


class FakeUser32:
    """Records the calls. ``register_result`` is what RegisterHotKey returns (0 means taken)."""

    def __init__(self, register_result: int = 1) -> None:
        self.register_result = register_result
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def RegisterHotKey(  # noqa: N802 - Win32 API name
        self, hwnd: int | None, hotkey_id: int, modifiers: int, vk: int
    ) -> int:
        self.calls.append(("RegisterHotKey", (hwnd, hotkey_id, modifiers, vk)))
        return self.register_result

    def UnregisterHotKey(self, hwnd: int | None, hotkey_id: int) -> int:  # noqa: N802 - Win32 name
        self.calls.append(("UnregisterHotKey", (hwnd, hotkey_id)))
        return 1


def _message(msg_id: int, wparam: int) -> wintypes.MSG:
    msg = wintypes.MSG()
    msg.message = msg_id
    msg.wParam = wparam
    return msg


def _counter() -> tuple[Callable[[], None], list[int]]:
    calls: list[int] = []

    def callback() -> None:
        calls.append(1)

    return callback, calls


def test_constants_are_ctrl_alt_f_with_no_repeat() -> None:
    assert SEARCH_MODIFIERS == 0x4003  # MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
    assert SEARCH_KEY == 0x46  # 'F'
    assert hotkey.MOD_CONTROL == 0x0002
    assert hotkey.MOD_ALT == 0x0001
    assert hotkey.MOD_NOREPEAT == 0x4000
    assert hotkey.WM_HOTKEY == 0x0312


def test_register_calls_register_hotkey_with_exact_values() -> None:
    user32 = FakeUser32()
    registrar = Win32HotkeyRegistrar(user32)
    callback, _calls = _counter()

    assert registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback) is True

    assert user32.calls == [("RegisterHotKey", (None, HOTKEY_ID, 0x4003, 0x46))]


def test_a_taken_key_gives_false_and_the_hotkey_stays_unused() -> None:
    user32 = FakeUser32(register_result=0)
    registrar = Win32HotkeyRegistrar(user32)
    callback, calls = _counter()

    assert registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback) is False
    assert registrar.handle(ctypes.addressof(_message(WM_HOTKEY, HOTKEY_ID))) is False
    assert calls == []


def test_hotkey_message_runs_the_callback_once() -> None:
    user32 = FakeUser32()
    registrar = Win32HotkeyRegistrar(user32)
    callback, calls = _counter()
    registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback)
    message = _message(WM_HOTKEY, HOTKEY_ID)

    assert registrar.handle(ctypes.addressof(message)) is True

    assert calls == [1]


def test_other_messages_and_other_ids_are_not_the_hotkey() -> None:
    registrar = Win32HotkeyRegistrar(FakeUser32())
    callback, calls = _counter()
    registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback)

    other_message = _message(0x0100, HOTKEY_ID)  # WM_KEYDOWN
    other_id = _message(WM_HOTKEY, HOTKEY_ID + 1)

    assert registrar.handle(ctypes.addressof(other_message)) is False
    assert registrar.handle(ctypes.addressof(other_id)) is False
    assert calls == []


def test_unregister_calls_unregister_hotkey_once() -> None:
    user32 = FakeUser32()
    registrar = Win32HotkeyRegistrar(user32)
    callback, calls = _counter()
    registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback)

    registrar.unregister()
    registrar.unregister()

    assert user32.calls[-1] == ("UnregisterHotKey", (None, HOTKEY_ID))
    assert [name for name, _args in user32.calls].count("UnregisterHotKey") == 1
    assert registrar.handle(ctypes.addressof(_message(WM_HOTKEY, HOTKEY_ID))) is False
    assert calls == []


def test_unregister_without_register_calls_nothing() -> None:
    user32 = FakeUser32()

    Win32HotkeyRegistrar(user32).unregister()

    assert user32.calls == []


def test_no_hotkey_registrar_never_registers() -> None:
    registrar = NoHotkeyRegistrar()
    callback, calls = _counter()

    assert registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback) is False
    registrar.unregister()
    assert registrar.handle(ctypes.addressof(_message(WM_HOTKEY, HOTKEY_ID))) is False
    assert calls == []


@pytest.mark.windows
def test_real_register_and_unregister_round_trip() -> None:
    registrar = Win32HotkeyRegistrar(hotkey.load_user32())
    callback, _calls = _counter()

    registered = registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback)
    if not registered:
        pytest.skip("Ctrl+Alt+F is already used by another program on this machine")
    registrar.unregister()
    # After unregistering, registering again must succeed.
    again = registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback)
    registrar.unregister()

    assert again is True


@pytest.mark.windows
def test_real_posted_hotkey_message_reaches_the_callback() -> None:
    user32 = hotkey.load_user32()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    post_message = user32.PostThreadMessageW
    post_message.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    post_message.restype = wintypes.BOOL
    peek_message = user32.PeekMessageW
    peek_message.argtypes = [
        ctypes.POINTER(wintypes.MSG),
        wintypes.HWND,
        wintypes.UINT,
        wintypes.UINT,
        wintypes.UINT,
    ]
    peek_message.restype = wintypes.BOOL
    registrar = Win32HotkeyRegistrar(user32)
    callback, calls = _counter()
    if not registrar.register(SEARCH_MODIFIERS, SEARCH_KEY, callback):
        pytest.skip("Ctrl+Alt+F is already used by another program on this machine")
    try:
        thread_id = kernel32.GetCurrentThreadId()
        post_message(thread_id, WM_HOTKEY, HOTKEY_ID, 0)
        msg = wintypes.MSG()
        assert peek_message(ctypes.byref(msg), None, 0, 0, 0x0001)  # PM_REMOVE
        handled = registrar.handle(ctypes.addressof(msg))
    finally:
        registrar.unregister()

    assert handled is True
    assert calls == [1]


@pytest.mark.windows
def test_default_registrar_is_the_win32_one_on_windows() -> None:
    assert isinstance(hotkey.default_registrar(), Win32HotkeyRegistrar)
