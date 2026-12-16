"""Tests for tax code (MST) parsing and the check digit (M13-T01).

Valid codes are computed at runtime from a prefix, never written as literals: the repo
hygiene scan refuses any valid tax code committed to the repository.
"""

from __future__ import annotations

import random

import pytest

from docsearch.text.tax_code import (
    WEIGHTS,
    TaxCode,
    TaxCodeForm,
    check_digit,
    is_valid_tax_code,
    parse_tax_code,
)

PREFIX = "010123456"  # fictional prefix; its check digit is 5 (asserted below)
EN_DASH = chr(0x2013)
FULLWIDTH_ZERO = 0xFF10  # U+FF10 is FULLWIDTH DIGIT ZERO; ASCII digit d maps to +d


def _full_width(text: str) -> str:
    """Replace each ASCII digit with its full-width twin (not ASCII, must be rejected)."""
    return "".join(chr(FULLWIDTH_ZERO + int(ch)) if ch.isdigit() else ch for ch in text)


def _valid(prefix9: str) -> str:
    """Ten-digit code for a prefix whose check digit exists."""
    digit = check_digit(prefix9)
    assert digit is not None, f"prefix {prefix9} has no valid check digit"
    return prefix9 + str(digit)


def _wrong(prefix9: str) -> str:
    """Ten-digit code whose last digit is not the check digit."""
    digit = check_digit(prefix9)
    assert digit is not None, f"prefix {prefix9} has no valid check digit"
    return prefix9 + str((digit + 1) % 10)


def _prefix_without_check_digit() -> str:
    for n in range(10_000):
        prefix = f"{n:09d}"
        if check_digit(prefix) is None:
            return prefix
    raise AssertionError("no prefix without a check digit found")


def _reference_check(prefix9: str) -> int | None:
    """Independent re-implementation of the formula (same as the hygiene scan)."""
    total = 0
    for i in range(9):
        total += int(prefix9[i]) * WEIGHTS[i]
    value = 10 - total % 11
    return value if value <= 9 else None


def test_check_digit_matches_hygiene_formula() -> None:
    rng = random.Random(20240601)
    prefixes = ["".join(rng.choice("0123456789") for _ in range(9)) for _ in range(200)]
    for prefix in prefixes:
        assert check_digit(prefix) == _reference_check(prefix), prefix


def test_check_digit_known_value_and_bad_input() -> None:
    assert check_digit(PREFIX) == 5
    with pytest.raises(ValueError):
        check_digit("12345678")
    with pytest.raises(ValueError):
        check_digit("1234567890")
    with pytest.raises(ValueError):
        check_digit(_full_width("123456789"))


def test_company_valid() -> None:
    code = _valid(PREFIX)
    assert parse_tax_code(code) == TaxCode(code, TaxCodeForm.COMPANY, True)
    assert is_valid_tax_code(code)


def test_company_wrong_check_digit() -> None:
    code = _wrong(PREFIX)
    assert parse_tax_code(code) == TaxCode(code, TaxCodeForm.COMPANY, False)
    assert not is_valid_tax_code(code)


def test_prefix_without_valid_digit() -> None:
    prefix = _prefix_without_check_digit()
    code = prefix + "0"
    assert parse_tax_code(code) == TaxCode(code, TaxCodeForm.COMPANY, False)
    assert not is_valid_tax_code(code)


def test_branch_with_dash_spaces_en_dash_and_13_digits() -> None:
    base = _valid(PREFIX)
    expected = TaxCode(f"{base}-001", TaxCodeForm.BRANCH, True)
    variants = [
        f"{base}-001",
        f"{base} - 001",
        f"{base}{EN_DASH}001",
        f"{base} {EN_DASH} 001",
        f"{base}001",
    ]
    for text in variants:
        assert parse_tax_code(text) == expected, text
        assert is_valid_tax_code(text), text


def test_branch_with_wrong_check_digit() -> None:
    base = _wrong(PREFIX)
    assert parse_tax_code(f"{base}-002") == TaxCode(f"{base}-002", TaxCodeForm.BRANCH, False)
    assert not is_valid_tax_code(f"{base}-002")


def test_branch_000_rejected() -> None:
    base = _valid(PREFIX)
    assert parse_tax_code(f"{base}-000") is None
    assert parse_tax_code(f"{base}000") is None
    assert not is_valid_tax_code(f"{base}-000")


def test_personal_12_digits() -> None:
    personal = "1" * 12
    assert parse_tax_code(personal) == TaxCode(personal, TaxCodeForm.PERSONAL, None)
    assert is_valid_tax_code(personal)


def test_wrong_lengths() -> None:
    for length in (9, 11, 14):
        text = "1" * length
        assert parse_tax_code(text) is None, length
        assert not is_valid_tax_code(text), length


def test_non_ascii_digits_rejected() -> None:
    full_width = _full_width(_valid(PREFIX))
    assert parse_tax_code(full_width) is None
    assert parse_tax_code(_valid(PREFIX) + "-" + _full_width("001")) is None
    assert parse_tax_code("1" * 11 + chr(0x0663)) is None  # Arabic-Indic digit three
    assert not is_valid_tax_code(full_width)


def test_mst_prefix_and_spaces_stripped() -> None:
    code = _valid(PREFIX)
    expected = TaxCode(code, TaxCodeForm.COMPANY, True)
    for text in (f"MST: {code}", f"mst {code}", f"  MST:{code}  ", f"M.S.T: {code[:5]} {code[5:]}"):
        assert parse_tax_code(text) == expected, text
    dotted = f"{code[:3]}.{code[3:6]}.{code[6:]}"
    assert parse_tax_code(dotted) == expected


def test_mst_is_only_a_prefix() -> None:
    code = _valid(PREFIX)
    assert parse_tax_code(f"{code}MST001") is None


def test_empty_and_letters() -> None:
    for text in ("", "   ", "MST", "MST:", "abc", f"{_valid(PREFIX)}A", "MST - 0101"):
        assert parse_tax_code(text) is None, text
        assert not is_valid_tax_code(text), text
