"""Tests for the document field and record domain objects and their validation (M15-T01)."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
    FieldValue,
    ReadField,
    RecordSource,
    TextSpan,
)
from docsearch.domain.preview import Highlight

MARKER = "Mốc Kiểm Tra 4417"
READ_DATE = date(2025, 5, 3)
CORRECTED_DATE = date(2025, 6, 1)
ANSWERED = datetime(2026, 1, 2, 9, 0, tzinfo=UTC)


def _span(**overrides: Any) -> TextSpan:
    values: dict[str, Any] = {"start": 0, "end": 10}
    values.update(overrides)
    return TextSpan(**values)


def _read(**overrides: Any) -> ReadField:
    values: dict[str, Any] = {
        "name": "signing_date",
        "raw": "Ngày 3 tháng 5 năm 2025",
        "value": READ_DATE,
        "page": 1,
        "level": FieldLevel.SURE,
        "index": 0,
        "span": _span(),
        "box": None,
        "reasons": (),
    }
    values.update(overrides)
    return ReadField(**values)


def _answer(**overrides: Any) -> FieldAnswer:
    values: dict[str, Any] = {
        "state": FieldState.CONFIRMED,
        "answered_at": ANSWERED,
        "value": None,
    }
    values.update(overrides)
    return FieldAnswer(**values)


def _field(**overrides: Any) -> DocumentField:
    values: dict[str, Any] = {"read": _read(), "answer": None}
    values.update(overrides)
    return DocumentField(**values)


def _record(**overrides: Any) -> DocumentRecord:
    values: dict[str, Any] = {
        "doc_type": DocumentType.CONTRACT,
        "source": RecordSource.TEXT,
        "rules_version": 1,
        "fields": (),
    }
    values.update(overrides)
    return DocumentRecord(**values)


def _answer_for(state: FieldState) -> FieldAnswer | None:
    if state is FieldState.READ:
        return None
    value = CORRECTED_DATE if state is FieldState.CORRECTED else None
    return _answer(state=state, value=value)


def test_minimal_field() -> None:
    field = _field()
    assert field.read.name == "signing_date"
    assert field.read.value == READ_DATE
    assert field.read.index == 0
    assert field.read.reasons == ()
    assert field.answer is None
    assert field.state is FieldState.READ
    assert field.effective == READ_DATE
    assert field.is_settled is True
    record = _record()
    assert record.fields == ()
    assert record.rules_version == 1


def test_objects_are_frozen_and_slotted() -> None:
    objects: tuple[tuple[object, str], ...] = (
        (_span(), "start"),
        (_read(), "name"),
        (_answer(), "state"),
        (_field(), "read"),
        (_record(), "doc_type"),
    )
    for obj, attr in objects:
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(obj, attr, None)
        assert not hasattr(obj, "__dict__")


def test_enum_values_are_stable() -> None:
    assert [item.value for item in DocumentType] == ["contract", "invoice"]
    assert [item.value for item in RecordSource] == ["text", "scan", "word"]
    assert [item.value for item in FieldLevel] == ["sure", "check"]
    assert [item.value for item in FieldState] == ["read", "confirmed", "corrected", "rejected"]


@pytest.mark.parametrize(("start", "end"), [(-1, 5), (3, 3), (5, 2), (True, 5)])
def test_bad_span_rejected(start: Any, end: Any) -> None:
    with pytest.raises(ValueError):
        _span(start=start, end=end)


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"name": "Signing"}, id="upper-case-name"),
        pytest.param({"name": "1st_date"}, id="digit-first-name"),
        pytest.param({"name": "signing date"}, id="space-in-name"),
        pytest.param({"reasons": ("Bad Reason",)}, id="upper-case-reason"),
        pytest.param({"reasons": ("ok_reason", "no-dash")}, id="dash-in-reason"),
        pytest.param({"raw": "   "}, id="blank-raw"),
        pytest.param({"page": 0}, id="page-zero"),
        pytest.param({"page": True}, id="page-bool"),
        pytest.param({"index": -1}, id="negative-index"),
        pytest.param({"index": True}, id="index-bool"),
        pytest.param({"span": None, "box": None}, id="no-span-no-box"),
    ],
)
def test_bad_field_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        _read(**overrides)


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("   ", id="blank-text"),
        pytest.param(Decimal("NaN"), id="nan"),
        pytest.param(Decimal("Infinity"), id="infinity"),
        pytest.param(datetime(2025, 5, 3, 10, 0), id="datetime"),
        pytest.param(1.5, id="float"),
        pytest.param(3, id="int"),
        pytest.param(True, id="bool"),
    ],
)
def test_bad_value_rejected(value: Any) -> None:
    with pytest.raises(ValueError):
        _read(value=value)


def test_box_only_field_is_valid() -> None:
    box = Highlight(x0=0.1, y0=0.2, x1=0.3, y1=0.4)
    field = _read(span=None, box=box)
    assert field.span is None
    assert field.box == box


def test_answer_rules() -> None:
    with pytest.raises(ValueError):
        _answer(state=FieldState.READ)
    with pytest.raises(ValueError):
        _answer(state=FieldState.CORRECTED, value=None)
    with pytest.raises(ValueError):
        _answer(state=FieldState.CONFIRMED, value=CORRECTED_DATE)
    with pytest.raises(ValueError):
        _answer(state=FieldState.REJECTED, value=CORRECTED_DATE)
    with pytest.raises(ValueError):
        _answer(answered_at=datetime(2026, 1, 2, 9, 0))
    with pytest.raises(ValueError):
        _answer(state=FieldState.CORRECTED, value=Decimal("NaN"))
    assert _answer(state=FieldState.CORRECTED, value=CORRECTED_DATE).value == CORRECTED_DATE
    assert _answer(state=FieldState.REJECTED).value is None


@pytest.mark.parametrize(
    ("read_value", "corrected"),
    [
        pytest.param(READ_DATE, "2025-06-01", id="date-to-text"),
        pytest.param(Decimal("1000"), "1000", id="decimal-to-text"),
        pytest.param("Công ty A", Decimal("5"), id="text-to-decimal"),
        pytest.param(Decimal("1000"), 1000.0, id="decimal-to-float"),
    ],
)
def test_corrected_value_keeps_the_type(read_value: FieldValue, corrected: Any) -> None:
    with pytest.raises(ValueError):
        DocumentField(
            read=_read(value=read_value),
            answer=_answer(state=FieldState.CORRECTED, value=corrected),
        )


def test_corrected_value_of_the_same_type_is_valid() -> None:
    field = _field(
        read=_read(value=Decimal("1000")),
        answer=_answer(state=FieldState.CORRECTED, value=Decimal("1200")),
    )
    assert field.effective == Decimal("1200")


@pytest.mark.parametrize(
    ("level", "state", "settled"),
    [
        pytest.param(FieldLevel.SURE, FieldState.READ, True, id="sure-read"),
        pytest.param(FieldLevel.SURE, FieldState.CONFIRMED, True, id="sure-confirmed"),
        pytest.param(FieldLevel.SURE, FieldState.CORRECTED, True, id="sure-corrected"),
        pytest.param(FieldLevel.SURE, FieldState.REJECTED, False, id="sure-rejected"),
        pytest.param(FieldLevel.CHECK, FieldState.READ, False, id="check-read"),
        pytest.param(FieldLevel.CHECK, FieldState.CONFIRMED, True, id="check-confirmed"),
        pytest.param(FieldLevel.CHECK, FieldState.CORRECTED, True, id="check-corrected"),
        pytest.param(FieldLevel.CHECK, FieldState.REJECTED, False, id="check-rejected"),
    ],
)
def test_state_effective_and_settled(level: FieldLevel, state: FieldState, settled: bool) -> None:
    field = _field(read=_read(level=level), answer=_answer_for(state))
    assert field.state is state
    if state is FieldState.CORRECTED:
        expected: FieldValue | None = CORRECTED_DATE
    elif state is FieldState.REJECTED:
        expected = None
    else:
        expected = READ_DATE
    assert field.effective == expected
    assert field.is_settled is settled
    assert field.read.value == READ_DATE


def test_record_lookup() -> None:
    second = _field(read=_read(name="party_name", index=1, value="Công ty Hai"))
    first = _field(read=_read(name="party_name", index=0, value="Công ty Một"))
    date_field = _field()
    record = _record(fields=(second, date_field, first))
    assert record.get("party_name") is first
    assert record.get("party_name", 1) is second
    assert record.get("party_name", 2) is None
    assert record.get("missing") is None
    assert record.get("signing_date") is date_field
    assert record.all_of("party_name") == (first, second)
    assert record.all_of("missing") == ()


def test_duplicate_keys_and_bad_version_rejected() -> None:
    with pytest.raises(ValueError):
        _record(fields=(_field(), _field()))
    with pytest.raises(ValueError):
        _record(rules_version=0)
    with pytest.raises(ValueError):
        _record(rules_version=True)


def test_needs_checking() -> None:
    check = _read(level=FieldLevel.CHECK)
    assert _record(fields=(_field(read=check),)).needs_checking is True
    assert _record(fields=(_field(read=_read()),)).needs_checking is False
    for state in (FieldState.CONFIRMED, FieldState.CORRECTED, FieldState.REJECTED):
        answered = _field(read=check, answer=_answer_for(state))
        assert _record(fields=(answered,)).needs_checking is False
    assert _record().needs_checking is False


def test_errors_do_not_contain_document_text() -> None:
    builders: tuple[Any, ...] = (
        lambda: _read(raw=MARKER, page=0),
        lambda: _read(raw=MARKER, value=Decimal("NaN")),
        lambda: _read(raw=MARKER, value=datetime(2025, 5, 3, 10, 0)),
        lambda: _read(raw=MARKER, span=None, box=None),
        lambda: _read(raw=MARKER, name=MARKER),
        lambda: _field(
            read=_read(raw=MARKER),
            answer=_answer(state=FieldState.CORRECTED, value=MARKER),
        ),
        lambda: _field(read=_read(raw=MARKER), answer=_answer(state=FieldState.READ, value=None)),
    )
    for build in builders:
        with pytest.raises(ValueError) as info:
            build()
        assert MARKER not in str(info.value)
