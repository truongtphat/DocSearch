"""Test-only number to Vietnamese words, standard modern spelling (M13-T02).

``spell(1200000)`` gives "một triệu hai trăm nghìn". Lowercase, no capital letter. Used to write
the amount in words of the synthetic e-invoices and by the tests of the number-words reader
(M13-T04). Not product code: nothing in ``docsearch`` imports it. Pure functions, no I/O.

Rules: "mười" for 10 and "mươi" after a digit (20+); "linh" for an empty tens place inside a
group that is not the first; "mốt" for 1, "tư" for 4 and "lăm" for 5 after the tens; "không
trăm" for an empty hundreds place of an inner group; empty groups are skipped.
"""

from __future__ import annotations

from typing import Final

MAX_VALUE: Final = 999_999_999_999

_DIGITS: Final = (
    "không",
    "một",
    "hai",
    "ba",
    "bốn",
    "năm",
    "sáu",
    "bảy",
    "tám",
    "chín",
)
# Scale words for the groups of three digits, from the largest group down.
_SCALES: Final = (
    (1_000_000_000, "tỷ"),
    (1_000_000, "triệu"),
    (1_000, "nghìn"),
    (1, ""),
)


def _tens_words(tens: int, units: int) -> list[str]:
    """Words for a two-digit remainder with a non-zero tens or units value (tens >= 1)."""
    if tens == 1:
        return ["mười", {5: "lăm"}.get(units, _DIGITS[units] if units else "")]
    unit_word = {1: "mốt", 4: "tư", 5: "lăm"}.get(units, _DIGITS[units] if units else "")
    return [f"{_DIGITS[tens]} mươi", unit_word]


def _group_words(value: int, inner: bool) -> list[str]:
    """Words for a group of 1 to 999; ``inner`` is True when a larger group is written."""
    hundreds, rest = divmod(value, 100)
    tens, units = divmod(rest, 10)
    words: list[str] = []
    if hundreds:
        words += [_DIGITS[hundreds], "trăm"]
    elif inner:
        words += ["không", "trăm"]
    if rest == 0:
        return words
    if tens == 0:
        if hundreds or inner:
            words.append("linh")
        words.append("năm" if units == 5 else _DIGITS[units])
        return words
    return words + [w for w in _tens_words(tens, units) if w]


def spell(number: int) -> str:
    """Spell ``number`` (0 to 999 999 999 999) in Vietnamese, lowercase.

    Raises ValueError outside that range, and for a bool or any non-int.
    """
    if isinstance(number, bool) or not isinstance(number, int):
        raise ValueError("spell needs an int")
    if not 0 <= number <= MAX_VALUE:
        raise ValueError("spell needs a value from 0 to 999 999 999 999")
    if number == 0:
        return _DIGITS[0]
    words: list[str] = []
    started = False
    remaining = number
    for scale_value, scale_word in _SCALES:
        group, remaining = divmod(remaining, scale_value)
        if group == 0:
            continue
        words += _group_words(group, inner=started)
        if scale_word:
            words.append(scale_word)
        started = True
    return " ".join(words)
