"""Typed readings of dates and amounts (moved from the field sheet, M15-T10).

The names stay importable from the field sheet model, and the moved functions behave as before.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from docsearch.accuracy import field_sheet_model
from docsearch.text import typed_values


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("04/03/2026", date(2026, 3, 4)),
        ("2026-03-04", date(2026, 3, 4)),
        (" 4/3/2026 ", date(2026, 3, 4)),
    ],
)
def test_both_date_forms_are_read(text: str, expected: date) -> None:
    assert typed_values.parse_date(text) == expected


@pytest.mark.parametrize("text", ["31/02/2026", "04-03-2026", "2026/03/04", "soon"])
def test_a_bad_date_is_refused_with_a_fixed_reason(text: str) -> None:
    with pytest.raises(ValueError) as caught:
        typed_values.parse_date(text)
    assert text not in str(caught.value)


@pytest.mark.parametrize(
    ("text", "currency", "expected"),
    [
        ("1.250", "VND", Decimal("1250")),
        ("1.250", "vnd", Decimal("1250")),
        ("1.250.000", None, Decimal("1250000")),
        ("1,250,000", "USD", Decimal("1250000")),
        ("12500.00", None, Decimal("12500.00")),
        ("12,5", "EUR", Decimal("12.5")),
        ("-7", "VND", Decimal("-7")),
    ],
)
def test_amounts_are_read(text: str, currency: str | None, expected: Decimal) -> None:
    assert typed_values.parse_amount(text, currency) == expected


@pytest.mark.parametrize(("text", "currency"), [("1.250", None), ("1.250", "USD")])
def test_one_separator_and_three_digits_is_ambiguous_outside_vnd(
    text: str, currency: str | None
) -> None:
    with pytest.raises(ValueError, match="thousands only for VND"):
        typed_values.parse_amount(text, currency)


def test_the_field_sheet_model_keeps_the_names() -> None:
    assert field_sheet_model.parse_date is typed_values.parse_date
    assert field_sheet_model.parse_amount is typed_values.parse_amount
    assert field_sheet_model.VND == typed_values.VND
