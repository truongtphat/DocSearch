"""Certainty: sure or check, with the reasons in a fixed order (M15-T05)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource, TextSpan
from docsearch.fields.certainty import (
    COMPETING_VALUES,
    CROSS_CHECKED,
    LABELLED,
    NO_LABEL,
    UNCONFIRMED_SCAN,
    judge,
    to_field,
)
from docsearch.fields.finders.base import DIGIT_REPAIRED, Found


def _found(value: str | Decimal = "2026", doubts: tuple[str, ...] = ()) -> Found:
    return Found(value=value, raw="2O26", page=1, span=TextSpan(10, 14), doubts=doubts)


def test_labelled_clean_text_is_sure_with_the_positive_reason() -> None:
    assert judge(_found(), source=RecordSource.TEXT, labelled=True) == (
        FieldLevel.SURE,
        (LABELLED,),
    )


def test_a_doubt_from_the_finder_is_check_and_comes_first() -> None:
    level, reasons = judge(
        _found(doubts=(DIGIT_REPAIRED,)), source=RecordSource.TEXT, labelled=False
    )
    assert level is FieldLevel.CHECK
    assert reasons == (DIGIT_REPAIRED, NO_LABEL)


def test_no_label_alone_is_check() -> None:
    assert judge(_found(), source=RecordSource.TEXT, labelled=False) == (
        FieldLevel.CHECK,
        (NO_LABEL,),
    )


def test_rival_with_a_different_value_is_check_and_the_same_value_is_not() -> None:
    other = _found(value="2027")
    same = _found(value="2026")
    assert judge(_found(), source=RecordSource.TEXT, labelled=True, rivals=[other]) == (
        FieldLevel.CHECK,
        (COMPETING_VALUES,),
    )
    assert judge(_found(), source=RecordSource.TEXT, labelled=True, rivals=[same]) == (
        FieldLevel.SURE,
        (LABELLED,),
    )


def test_a_disagreeing_second_reading_is_check() -> None:
    level, reasons = judge(_found(), source=RecordSource.TEXT, labelled=True, agrees=False)
    assert level is FieldLevel.CHECK
    assert reasons == ("check_failed",)


def test_agreeing_second_reading_adds_cross_checked_to_sure() -> None:
    level, reasons = judge(_found(), source=RecordSource.TEXT, labelled=True, agrees=True)
    assert level is FieldLevel.SURE
    assert reasons == (LABELLED, CROSS_CHECKED)


def test_scan_needs_a_confirming_second_reading_to_be_sure() -> None:
    assert judge(_found(), source=RecordSource.SCAN, labelled=True) == (
        FieldLevel.CHECK,
        (UNCONFIRMED_SCAN,),
    )
    assert judge(_found(), source=RecordSource.SCAN, labelled=True, agrees=None) == (
        FieldLevel.CHECK,
        (UNCONFIRMED_SCAN,),
    )
    level, _ = judge(_found(), source=RecordSource.SCAN, labelled=True, agrees=True)
    assert level is FieldLevel.SURE


def test_all_reasons_are_listed_in_the_fixed_order() -> None:
    level, reasons = judge(
        _found(doubts=("ambiguous_date",)),
        source=RecordSource.SCAN,
        labelled=False,
        rivals=[_found(value="2027")],
        agrees=False,
    )
    assert level is FieldLevel.CHECK
    assert reasons == (
        "ambiguous_date",
        NO_LABEL,
        COMPETING_VALUES,
        "check_failed",
        UNCONFIRMED_SCAN,
    )


@pytest.mark.parametrize("doubt", ["digit_repaired", "spacing_repaired", "ambiguous_separator"])
def test_no_repaired_or_ambiguous_value_can_be_sure(doubt: str) -> None:
    level, _ = judge(
        _found(value=Decimal(1250000), doubts=(doubt,)),
        source=RecordSource.TEXT,
        labelled=True,
        agrees=True,
    )
    assert level is FieldLevel.CHECK


def test_to_field_keeps_the_raw_passage_span_and_reasons() -> None:
    found = _found(value=Decimal("12.5"))
    field = to_field("contract_value", found, FieldLevel.CHECK, (NO_LABEL,), index=1)
    assert (field.name, field.raw, field.value, field.page) == (
        "contract_value",
        "2O26",
        Decimal("12.5"),
        1,
    )
    assert (field.level, field.index, field.span, field.reasons) == (
        FieldLevel.CHECK,
        1,
        TextSpan(10, 14),
        (NO_LABEL,),
    )
