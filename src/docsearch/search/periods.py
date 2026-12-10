"""Date values of the ``date:`` and ``year:`` filters, resolved to inclusive days (M11-T02, D-080).

Pure functions. "Today" is a parameter and is never read from the clock here, so every value
resolves the same way in tests. A ``date:`` value is a quick period word (:class:`Period`),
``YYYY-MM-DD``, ``YYYY-MM-DD..YYYY-MM-DD``, ``YYYY-MM`` or ``YYYY-Qn``. A ``year:`` value is
``YYYY`` or ``YYYY-YYYY``. Every result is an inclusive ``(first, last)`` pair of days.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Callable
from datetime import date, timedelta

from docsearch.domain.search_spec import Period
from docsearch.search.errors import QueryError

_YEAR_RANGE = re.compile(r"(\d{4})(?:-(\d{4}))?")
_DATE_RANGE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:\.\.(\d{4}-\d{2}-\d{2}))?")
_MONTH = re.compile(r"(\d{4})-(\d{2})")
_QUARTER = re.compile(r"(\d{4})-[Qq]([1-4])")
_PERIODS: dict[str, Period] = {period.value: period for period in Period}
_MONTHS_PER_QUARTER = 3
_MONTHS_PER_YEAR = 12
_LAST_7_DAYS_BACK = 6  # 7 days counting today

DATE_FORMS: str = "YYYY-MM-DD, YYYY-MM-DD..YYYY-MM-DD, YYYY-MM, YYYY-Qn, or one of: " + ", ".join(
    period.value for period in Period
)


def _iso_day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise QueryError("date filter has an invalid calendar date") from None


def _day_range(first_text: str, last_text: str) -> tuple[date, date]:
    start = _iso_day(first_text)
    end = _iso_day(last_text)
    if start > end:
        raise QueryError("date filter range starts after it ends")
    return start, end


def _whole_year(year: int) -> tuple[date, date]:
    return date(year, 1, 1), date(year, _MONTHS_PER_YEAR, 31)


def month_bounds(year: int, month: int) -> tuple[date, date]:
    """The first and last day of a calendar month (leap years included)."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    """The first day of quarter 1..4 and the last day of the same quarter (Q1 = Jan-Mar)."""
    first_month = _MONTHS_PER_QUARTER * (quarter - 1) + 1
    last_month = first_month + _MONTHS_PER_QUARTER - 1
    return date(year, first_month, 1), month_bounds(year, last_month)[1]


def _quarter_of(today: date) -> int:
    return (today.month - 1) // _MONTHS_PER_QUARTER + 1


def _previous_month(today: date) -> tuple[int, int]:
    if today.month == 1:
        return today.year - 1, _MONTHS_PER_YEAR
    return today.year, today.month - 1


def _previous_quarter(today: date) -> tuple[int, int]:
    quarter = _quarter_of(today)
    if quarter == 1:
        return today.year - 1, 4
    return today.year, quarter - 1


_RESOLVERS: dict[Period, Callable[[date], tuple[date, date]]] = {
    Period.TODAY: lambda today: (today, today),
    Period.LAST_7_DAYS: lambda today: (today - timedelta(days=_LAST_7_DAYS_BACK), today),
    Period.THIS_MONTH: lambda today: month_bounds(today.year, today.month),
    Period.LAST_MONTH: lambda today: month_bounds(*_previous_month(today)),
    Period.THIS_QUARTER: lambda today: quarter_bounds(today.year, _quarter_of(today)),
    Period.LAST_QUARTER: lambda today: quarter_bounds(*_previous_quarter(today)),
    Period.THIS_YEAR: lambda today: _whole_year(today.year),
    Period.LAST_YEAR: lambda today: _whole_year(today.year - 1),
}


def period_bounds(period: Period, today: date) -> tuple[date, date]:
    """The inclusive days of a quick period, counted from ``today`` (days after it included)."""
    return _RESOLVERS[period](today)


def year_bounds(value: str) -> tuple[date, date]:
    """``YYYY`` or ``YYYY-YYYY`` as the first and last day of those calendar years."""
    match = _YEAR_RANGE.fullmatch(value.strip())
    if match is None:
        raise QueryError("year filter must be YYYY or YYYY-YYYY")
    first = int(match.group(1))
    last = int(match.group(2) or first)
    if first > last:
        raise QueryError("year filter range starts after it ends")
    return _iso_day(f"{first:04d}-01-01"), _iso_day(f"{last:04d}-12-31")


def _check_year(year: int) -> None:
    """Refuse year 0: Python's dates start at year 1, so it would crash, not fail cleanly."""
    if year < 1:
        raise QueryError("date filter has an invalid calendar date")


def _month_value(year: int, month: int) -> tuple[date, date]:
    _check_year(year)
    if not 1 <= month <= _MONTHS_PER_YEAR:
        raise QueryError("date filter has an invalid calendar date")
    return month_bounds(year, month)


def _quarter_value(year: int, quarter: int) -> tuple[date, date]:
    _check_year(year)
    return quarter_bounds(year, quarter)


def date_bounds(value: str, today: date) -> tuple[date, date]:
    """The inclusive days of one ``date:`` filter value (see the module doc for the forms)."""
    text = value.strip()
    period = _PERIODS.get(text.lower())
    if period is not None:
        return period_bounds(period, today)
    if (match := _DATE_RANGE.fullmatch(text)) is not None:
        return _day_range(match.group(1), match.group(2) or match.group(1))
    if (match := _MONTH.fullmatch(text)) is not None:
        return _month_value(int(match.group(1)), int(match.group(2)))
    if (match := _QUARTER.fullmatch(text)) is not None:
        return _quarter_value(int(match.group(1)), int(match.group(2)))
    raise QueryError(f"date filter must be {DATE_FORMS}")
