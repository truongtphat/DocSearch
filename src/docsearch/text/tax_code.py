"""Vietnamese tax code (mã số thuế, MST) parsing and check digit (M13-T01, D-085).

This module owns the check-digit formula; later tasks and the tests call it. Pure functions,
no I/O. Never log the text that is passed in.

Forms: a company code has 10 digits (the last one is the check digit); a branch code is
10 digits, a dash and a 3-digit branch number (001-999), or 13 digits without the dash; a
personal ID (CCCD) has 12 digits and has no public check digit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

WEIGHTS: Final = (31, 29, 23, 19, 17, 13, 7, 5, 3)

_PREFIX_LEN: Final = 9
_DIGITS: Final = "0123456789"
_EN_DASH: Final = chr(0x2013)
_MST_PREFIX_RE = re.compile(r"mst:?", re.IGNORECASE)  # matched at the start only
_COMPANY_RE = re.compile(r"[0-9]{10}")
_BRANCH_RE = re.compile(r"([0-9]{10})-?([0-9]{3})")
_PERSONAL_RE = re.compile(r"[0-9]{12}")


class TaxCodeForm(StrEnum):
    """The three written forms of a tax code or personal ID."""

    COMPANY = "company"  # 10 digits, last is the check digit
    BRANCH = "branch"  # 10 digits + "-" + 3 digits (001-999); also 13 digits without dash
    PERSONAL = "personal"  # 12-digit personal ID number (CCCD): form only, no check digit


@dataclass(frozen=True, slots=True)
class TaxCode:
    """A parsed tax code.

    Attributes:
        digits: Canonical text: "0101234567", "0101234567-001" or "012345678901".
        form: The written form.
        check_ok: True or False for a company or branch code; None for a personal ID.
    """

    digits: str
    form: TaxCodeForm
    check_ok: bool | None


def _is_ascii_digits(text: str) -> bool:
    return len(text) > 0 and all(ch in _DIGITS for ch in text)


def check_digit(prefix9: str) -> int | None:
    """Check digit of the first nine digits: ``10 - (sum(d * w) % 11)``.

    Returns None when that value is 10, because no valid code has this prefix.
    Raises ValueError when the input is not exactly nine ASCII digits.
    """
    if len(prefix9) != _PREFIX_LEN or not _is_ascii_digits(prefix9):
        raise ValueError("a tax code check digit needs exactly nine ASCII digits")
    total = sum(int(d) * w for d, w in zip(prefix9, WEIGHTS, strict=True))
    value = 10 - total % 11
    return None if value == 10 else value


def _ten_digit_check_ok(ten: str) -> bool:
    expected = check_digit(ten[:_PREFIX_LEN])
    return expected is not None and expected == int(ten[_PREFIX_LEN])


def _compact(text: str) -> str:
    """Remove spaces, dots and the MST prefix; map the en dash to a hyphen."""
    compact = re.sub(r"[\s.]", "", text).replace(_EN_DASH, "-")
    prefix = _MST_PREFIX_RE.match(compact)
    return compact[prefix.end() :] if prefix else compact


def _company(digits: str) -> TaxCode:
    return TaxCode(digits, TaxCodeForm.COMPANY, _ten_digit_check_ok(digits))


def _branch(company: str, branch: str) -> TaxCode | None:
    if branch == "000":
        return None
    return TaxCode(f"{company}-{branch}", TaxCodeForm.BRANCH, _ten_digit_check_ok(company))


def parse_tax_code(text: str) -> TaxCode | None:
    """Parse a tax code or a personal ID; None when the text has no valid form.

    Spaces, dots, "MST" and "MST:" (case-insensitive) are ignored, and "-", " - " and the
    en dash all separate the 10 digits from the 3 branch digits. Only ASCII digits count.
    """
    compact = _compact(text)
    if _COMPANY_RE.fullmatch(compact):
        return _company(compact)
    branch = _BRANCH_RE.fullmatch(compact)
    if branch:
        return _branch(branch.group(1), branch.group(2))
    if _PERSONAL_RE.fullmatch(compact):
        return TaxCode(compact, TaxCodeForm.PERSONAL, None)
    return None


def is_valid_tax_code(text: str) -> bool:
    """True when the form is valid and, for company and branch codes, the check digit is right.

    A personal ID counts as valid when its form is valid (12 ASCII digits).
    """
    parsed = parse_tax_code(text)
    return parsed is not None and parsed.check_ok is not False
