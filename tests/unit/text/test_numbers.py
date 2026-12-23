"""Number and calendar reading shared by the finance tokens and the field finders (M15-T05)."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.text.languages import builtin_packs
from docsearch.text.numbers import calendar_date, split_number

VI = builtin_packs()[0].finance
EN = builtin_packs()[1].finance


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("1.500.000", ("1500000", "")),
        ("1.500", ("1500", "")),
        ("12", ("12", "")),
        ("1.250,50", ("1250", "50")),
        ("12,5", ("12", "5")),
    ],
)
def test_split_number_reads_vietnamese_separators(number: str, expected: tuple[str, str]) -> None:
    assert split_number(number, VI) == expected


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("1,250,000", ("1250000", "")),
        ("12,500.00", ("12500", "00")),
        ("1.500", ("1", "500")),
        ("12.5", ("12", "5")),
    ],
)
def test_split_number_reads_english_separators(number: str, expected: tuple[str, str]) -> None:
    assert split_number(number, EN) == expected


@pytest.mark.parametrize("number", ["1.25.000", "1,250.00.5", "12a3"])
def test_split_number_refuses_numbers_that_do_not_fit(number: str) -> None:
    assert split_number(number, VI) is None
    assert split_number(number, EN) is None


def test_calendar_date_accepts_a_real_date() -> None:
    assert calendar_date(2026, 3, 5) == date(2026, 3, 5)


@pytest.mark.parametrize(("year", "month", "day"), [(2026, 2, 29), (2026, 13, 1), (2026, 0, 1)])
def test_calendar_date_refuses_an_impossible_date(year: int, month: int, day: int) -> None:
    assert calendar_date(year, month, day) is None
