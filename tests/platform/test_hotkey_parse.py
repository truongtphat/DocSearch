"""Shortcut text parsing (M14-T12): the text form that the setting and the tray both use."""

from __future__ import annotations

import pytest

from docsearch.common.hotkey_text import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    MOD_SHIFT,
    MOD_WIN,
    HotkeySpec,
    format_hotkey,
    parse_hotkey,
)

DEFAULT_MODIFIERS = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT


def test_the_default_text_gives_ctrl_alt_f_with_no_repeat() -> None:
    spec = parse_hotkey("Ctrl+Alt+F")

    assert spec == HotkeySpec(modifiers=DEFAULT_MODIFIERS, vk=0x46, text="Ctrl+Alt+F")


def test_lower_case_and_spaces_are_normalised() -> None:
    spec = parse_hotkey(" ctrl + alt + f ")

    assert spec is not None
    assert spec.text == "Ctrl+Alt+F"
    assert spec.modifiers == DEFAULT_MODIFIERS


def test_three_modifiers_with_a_function_key() -> None:
    spec = parse_hotkey("Ctrl+Shift+F5")

    assert spec is not None
    assert spec.modifiers == MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT
    assert spec.vk == 0x74
    assert spec.text == "Ctrl+Shift+F5"


def test_the_windows_key_alone_with_a_letter_is_accepted() -> None:
    spec = parse_hotkey("Win+Q")

    assert spec == HotkeySpec(modifiers=MOD_WIN | MOD_NOREPEAT, vk=0x51, text="Win+Q")


def test_digits_and_function_keys_map_to_their_virtual_keys() -> None:
    digit = parse_hotkey("Alt+7")
    function = parse_hotkey("Alt+F12")

    assert digit is not None and digit.vk == 0x37
    assert function is not None and function.vk == 0x7B


@pytest.mark.parametrize(
    "text",
    ["", "   ", "F", "Shift+F", "Ctrl+Alt", "Ctrl+Alt+F+G", "Ctrl+Alt+é", "Ctrl+Alt+F13"],
)
def test_unusable_text_is_refused(text: str) -> None:
    assert parse_hotkey(text) is None


def test_a_repeated_modifier_is_refused() -> None:
    assert parse_hotkey("Ctrl+Ctrl+F") is None


def test_an_unknown_modifier_is_refused() -> None:
    assert parse_hotkey("Meta+F") is None


def test_format_gives_the_same_text_back_from_the_bits() -> None:
    spec = HotkeySpec(modifiers=MOD_SHIFT | MOD_ALT | MOD_NOREPEAT, vk=0x39, text="")

    assert format_hotkey(spec) == "Alt+Shift+9"
