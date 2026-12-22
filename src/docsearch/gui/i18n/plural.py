"""Catalog keys that say "1 file" and "2 files" (M14-T21).

English has a singular for exactly one; Vietnamese has one form, so its ``_one`` keys hold the same
text as the plural keys. The views ask this module for the key; no view compares counts itself.
"""

from __future__ import annotations

ONE_SUFFIX = "_one"


def count_key(key: str, count: int) -> str:
    """``key`` with ``_one`` added when ``count`` is exactly one, otherwise ``key``."""
    return f"{key}{ONE_SUFFIX}" if count == 1 else key


def pair_key(key: str, first: int, second: int) -> str:
    """The key of a text with two counts: the suffix names which of them is exactly one."""
    if first == 1 and second == 1:
        return f"{key}_both_one"
    if first == 1:
        return f"{key}_first_one"
    if second == 1:
        return f"{key}_second_one"
    return key


def unit_name_key(label: str, count: int) -> str:
    """The name of a unit in a result row: ``unit.page`` for one, ``unit_plural.page`` otherwise."""
    return f"unit.{label}" if count == 1 else f"unit_plural.{label}"
