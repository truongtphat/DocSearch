"""Keyboard shortcut text such as ``Ctrl+Alt+F``: parsing and formatting (M14-T12).

Pure functions with no Win32 call, so the settings loader can check a saved shortcut without
importing ``platform``. ``platform/hotkey.py`` registers the parsed :class:`HotkeySpec`.
"""

from __future__ import annotations

import string
from dataclasses import dataclass, replace

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
VK_0 = ord("0")
VK_A = ord("A")
VK_F1 = 0x70
F_KEY_COUNT = 12
WIN_TEXT = "Win"  # the Windows key in the text form


_MODIFIER_BITS: tuple[tuple[str, int], ...] = (
    ("Ctrl", MOD_CONTROL),
    ("Alt", MOD_ALT),
    ("Shift", MOD_SHIFT),
    (WIN_TEXT, MOD_WIN),
)
# The modifiers that make a shortcut usable: Shift alone is refused (it types capitals).
_CHORD_MODIFIERS = MOD_CONTROL | MOD_ALT | MOD_WIN


@dataclass(frozen=True, slots=True)
class HotkeySpec:
    """A shortcut ready for ``RegisterHotKey``: modifier bits, virtual key and its text form."""

    modifiers: int
    vk: int
    text: str


_KEY_VKS: dict[str, int] = {
    **{letter: VK_A + index for index, letter in enumerate(string.ascii_uppercase)},
    **{digit: VK_0 + index for index, digit in enumerate(string.digits)},
    **{f"F{number}": VK_F1 + number - 1 for number in range(1, F_KEY_COUNT + 1)},
}
_KEY_NAMES: dict[int, str] = {vk: name for name, vk in _KEY_VKS.items()}


def format_hotkey(spec: HotkeySpec) -> str:
    """The normalised text of ``spec``: modifiers in Ctrl, Alt, Shift, Win order, then the key."""
    names = [name for name, bit in _MODIFIER_BITS if spec.modifiers & bit]
    return "+".join([*names, _KEY_NAMES.get(spec.vk, "")])


def _modifier_bit(name: str) -> int | None:
    """The modifier bit of a case-insensitive modifier name, else None."""
    for label, bit in _MODIFIER_BITS:
        if name.lower() == label.lower():
            return bit
    return None


def normalised_hotkey(text: str) -> str:
    """The normalised text of a usable shortcut, or "" when ``text`` is empty or not usable."""
    spec = parse_hotkey(text)
    return spec.text if spec is not None else ""


def parse_hotkey(text: str) -> HotkeySpec | None:
    """Read ``Ctrl+Alt+F`` style text; None when it is empty or not a usable shortcut.

    Parts are separated by ``+`` and may have spaces around them; the last part is the key and
    the others are modifiers, each at most once. At least one of Ctrl, Alt or Win is required.
    ``MOD_NOREPEAT`` is always added so that holding the keys fires once.
    """
    parts = [part.strip() for part in text.split("+")]
    if len(parts) < 2 or not all(parts):
        return None
    *names, key_name = parts
    modifiers = _modifiers_of(names)
    vk = _KEY_VKS.get(key_name.upper())
    if modifiers is None or vk is None or not modifiers & _CHORD_MODIFIERS:
        return None
    spec = HotkeySpec(modifiers | MOD_NOREPEAT, vk, "")
    return replace(spec, text=format_hotkey(spec))


def _modifiers_of(names: list[str]) -> int | None:
    """The bits of the modifier names, or None when one is unknown or repeated."""
    modifiers = 0
    for name in names:
        bit = _modifier_bit(name)
        if bit is None or modifiers & bit:
            return None
        modifiers |= bit
    return modifiers
