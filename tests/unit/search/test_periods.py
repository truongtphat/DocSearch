"""Date values of the date: and year: filters and the quick periods (M11-T02, D-080).

Fixed dates only: "today" is always passed in, never read from the clock.
"""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.search_spec import Period
from docsearch.search.errors import QueryError
from docsearch.search.periods import (
    date_bounds,
    month_bounds,
    period_bounds,
    quarter_bounds,
    year_bounds,
)


def test_month_bounds_february_leap_and_common() -> None:
    assert month_bounds(2024, 2) == (date(2024, 2, 1), date(2024, 2, 29))
    assert month_bounds(2023, 2) == (date(2023, 2, 1), date(2023, 2, 28))
    assert month_bounds(2100, 2) == (date(2100, 2, 1), date(2100, 2, 28))
    assert month_bounds(2000, 2) == (date(2000, 2, 1), date(2000, 2, 29))


@pytest.mark.parametrize(
    ("quarter", "first", "last"),
    [
        (1, date(2024, 1, 1), date(2024, 3, 31)),
        (2, date(2024, 4, 1), date(2024, 6, 30)),
        (3, date(2024, 7, 1), date(2024, 9, 30)),
        (4, date(2024, 10, 1), date(2024, 12, 31)),
    ],
)
def test_quarter_bounds_each_quarter(quarter: int, first: date, last: date) -> None:
    assert quarter_bounds(2024, quarter) == (first, last)


# Every period on five fixed "today" values: 1 Jan, 31 Mar, 1 Oct, 31 Dec and 29 Feb (leap year).
@pytest.mark.parametrize(
    ("period", "today", "first", "last"),
    [
        # today 2024-01-01
        (Period.TODAY, date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 1)),
        (Period.LAST_7_DAYS, date(2024, 1, 1), date(2023, 12, 26), date(2024, 1, 1)),
        (Period.THIS_MONTH, date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 31)),
        (Period.LAST_MONTH, date(2024, 1, 1), date(2023, 12, 1), date(2023, 12, 31)),
        (Period.THIS_QUARTER, date(2024, 1, 1), date(2024, 1, 1), date(2024, 3, 31)),
        (Period.LAST_QUARTER, date(2024, 1, 1), date(2023, 10, 1), date(2023, 12, 31)),
        (Period.THIS_YEAR, date(2024, 1, 1), date(2024, 1, 1), date(2024, 12, 31)),
        (Period.LAST_YEAR, date(2024, 1, 1), date(2023, 1, 1), date(2023, 12, 31)),
        # today 2024-03-31
        (Period.TODAY, date(2024, 3, 31), date(2024, 3, 31), date(2024, 3, 31)),
        (Period.LAST_7_DAYS, date(2024, 3, 31), date(2024, 3, 25), date(2024, 3, 31)),
        (Period.THIS_MONTH, date(2024, 3, 31), date(2024, 3, 1), date(2024, 3, 31)),
        (Period.LAST_MONTH, date(2024, 3, 31), date(2024, 2, 1), date(2024, 2, 29)),
        (Period.THIS_QUARTER, date(2024, 3, 31), date(2024, 1, 1), date(2024, 3, 31)),
        (Period.LAST_QUARTER, date(2024, 3, 31), date(2023, 10, 1), date(2023, 12, 31)),
        (Period.THIS_YEAR, date(2024, 3, 31), date(2024, 1, 1), date(2024, 12, 31)),
        (Period.LAST_YEAR, date(2024, 3, 31), date(2023, 1, 1), date(2023, 12, 31)),
        # today 2024-10-01
        (Period.TODAY, date(2024, 10, 1), date(2024, 10, 1), date(2024, 10, 1)),
        (Period.LAST_7_DAYS, date(2024, 10, 1), date(2024, 9, 25), date(2024, 10, 1)),
        (Period.THIS_MONTH, date(2024, 10, 1), date(2024, 10, 1), date(2024, 10, 31)),
        (Period.LAST_MONTH, date(2024, 10, 1), date(2024, 9, 1), date(2024, 9, 30)),
        (Period.THIS_QUARTER, date(2024, 10, 1), date(2024, 10, 1), date(2024, 12, 31)),
        (Period.LAST_QUARTER, date(2024, 10, 1), date(2024, 7, 1), date(2024, 9, 30)),
        (Period.THIS_YEAR, date(2024, 10, 1), date(2024, 1, 1), date(2024, 12, 31)),
        (Period.LAST_YEAR, date(2024, 10, 1), date(2023, 1, 1), date(2023, 12, 31)),
        # today 2024-12-31
        (Period.TODAY, date(2024, 12, 31), date(2024, 12, 31), date(2024, 12, 31)),
        (Period.LAST_7_DAYS, date(2024, 12, 31), date(2024, 12, 25), date(2024, 12, 31)),
        (Period.THIS_MONTH, date(2024, 12, 31), date(2024, 12, 1), date(2024, 12, 31)),
        (Period.LAST_MONTH, date(2024, 12, 31), date(2024, 11, 1), date(2024, 11, 30)),
        (Period.THIS_QUARTER, date(2024, 12, 31), date(2024, 10, 1), date(2024, 12, 31)),
        (Period.LAST_QUARTER, date(2024, 12, 31), date(2024, 7, 1), date(2024, 9, 30)),
        (Period.THIS_YEAR, date(2024, 12, 31), date(2024, 1, 1), date(2024, 12, 31)),
        (Period.LAST_YEAR, date(2024, 12, 31), date(2023, 1, 1), date(2023, 12, 31)),
        # today 2024-02-29 (leap day)
        (Period.TODAY, date(2024, 2, 29), date(2024, 2, 29), date(2024, 2, 29)),
        (Period.LAST_7_DAYS, date(2024, 2, 29), date(2024, 2, 23), date(2024, 2, 29)),
        (Period.THIS_MONTH, date(2024, 2, 29), date(2024, 2, 1), date(2024, 2, 29)),
        (Period.LAST_MONTH, date(2024, 2, 29), date(2024, 1, 1), date(2024, 1, 31)),
        (Period.THIS_QUARTER, date(2024, 2, 29), date(2024, 1, 1), date(2024, 3, 31)),
        (Period.LAST_QUARTER, date(2024, 2, 29), date(2023, 10, 1), date(2023, 12, 31)),
        (Period.THIS_YEAR, date(2024, 2, 29), date(2024, 1, 1), date(2024, 12, 31)),
        (Period.LAST_YEAR, date(2024, 2, 29), date(2023, 1, 1), date(2023, 12, 31)),
    ],
)
def test_period_bounds(period: Period, today: date, first: date, last: date) -> None:
    assert period_bounds(period, today) == (first, last)


@pytest.mark.parametrize(
    ("value", "first", "last"),
    [
        ("2024-03", date(2024, 3, 1), date(2024, 3, 31)),
        ("2024-q3", date(2024, 7, 1), date(2024, 9, 30)),
        ("2024-Q3", date(2024, 7, 1), date(2024, 9, 30)),
        (" 2024-Q4 ", date(2024, 10, 1), date(2024, 12, 31)),
    ],
)
def test_date_bounds_month_and_quarter_forms(value: str, first: date, last: date) -> None:
    assert date_bounds(value, date(2024, 10, 1)) == (first, last)


def test_date_bounds_period_words_are_case_insensitive() -> None:
    today = date(2024, 10, 1)
    assert date_bounds("Last-Month", today) == (date(2024, 9, 1), date(2024, 9, 30))
    assert date_bounds("THIS-QUARTER", today) == (date(2024, 10, 1), date(2024, 12, 31))


@pytest.mark.parametrize(
    ("value", "first", "last"),
    [
        ("2024-02-10", date(2024, 2, 10), date(2024, 2, 10)),
        ("2024-01-01..2024-03-31", date(2024, 1, 1), date(2024, 3, 31)),
    ],
)
def test_date_bounds_existing_forms_unchanged(value: str, first: date, last: date) -> None:
    assert date_bounds(value, date(2024, 10, 1)) == (first, last)


@pytest.mark.parametrize(
    "value",
    ["2024-Q5", "2024-Q0", "yesterday", "last-8-days", "2024-3", "Q3-2024"],
)
def test_bad_date_values_name_the_accepted_forms(value: str) -> None:
    with pytest.raises(QueryError) as caught:
        date_bounds(value, date(2024, 10, 1))
    message = str(caught.value)
    assert "YYYY-Qn" in message
    assert "last-quarter" in message


@pytest.mark.parametrize("value", ["2024-13", "2024-00", "0000-03", "0000-Q1"])
def test_bad_month_numbers_are_invalid_calendar_dates(value: str) -> None:
    with pytest.raises(QueryError, match="date filter has an invalid calendar date"):
        date_bounds(value, date(2024, 10, 1))


def test_year_bounds_unchanged() -> None:
    assert year_bounds("2024") == (date(2024, 1, 1), date(2024, 12, 31))
    assert year_bounds("2023-2024") == (date(2023, 1, 1), date(2024, 12, 31))
    with pytest.raises(QueryError, match="year filter range starts after it ends"):
        year_bounds("2025-2024")
