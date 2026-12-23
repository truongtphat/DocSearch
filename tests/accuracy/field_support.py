"""Test helpers for the field accuracy harness (M15-T03).

Builds expected documents and read records by hand (fictional data only) and converts the
synthetic truth of ``docsearch_testkit`` into the harness's own types. Product code never
imports this module's testkit dependency; only tests do.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from docsearch.accuracy.field_eval import ExpectedDocument, ExpectedField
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
from docsearch_testkit.field_truth import FieldTruth

ANSWERED_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def exp(name: str, value: FieldValue, index: int = 0) -> ExpectedField:
    """An expected field."""
    return ExpectedField(name=name, value=value, index=index)


def expected(
    doc_type: DocumentType | None,
    group: str,
    *fields: ExpectedField,
    source: RecordSource = RecordSource.TEXT,
) -> ExpectedDocument:
    """An expected document of ``group``."""
    return ExpectedDocument(doc_type=doc_type, source=source, group=group, fields=fields)


def read(
    name: str,
    value: FieldValue,
    index: int = 0,
    *,
    level: FieldLevel = FieldLevel.SURE,
    answer: FieldAnswer | None = None,
) -> DocumentField:
    """A read field with a passage made from its value; ``answer`` is a person's answer."""
    raw = value.isoformat() if isinstance(value, date) else str(value)
    field = ReadField(
        name=name,
        raw=raw,
        value=value,
        page=1,
        level=level,
        index=index,
        span=TextSpan(0, len(raw)),
    )
    return DocumentField(read=field, answer=answer)


def corrected(value: FieldValue) -> FieldAnswer:
    """A person's correction to ``value``."""
    return FieldAnswer(state=FieldState.CORRECTED, answered_at=ANSWERED_AT, value=value)


def record(doc_type: DocumentType, *items: DocumentField) -> DocumentRecord:
    """A text record of ``doc_type`` with the given fields."""
    return DocumentRecord(
        doc_type=doc_type, source=RecordSource.TEXT, rules_version=1, fields=items
    )


def to_expected(truth: FieldTruth) -> ExpectedDocument:
    """The expected document of a synthetic truth; its group is the truth's split."""
    fields = tuple(ExpectedField(item.name, item.value, item.index) for item in truth.fields)
    return ExpectedDocument(
        doc_type=truth.doc_type,
        source=truth.source,
        group=truth.split.value,
        fields=fields,
    )


def to_record(truth: FieldTruth) -> DocumentRecord | None:
    """A record that reads the truth exactly, at level ``sure``; None for a non-contract."""
    if truth.doc_type is None:
        return None
    items = tuple(read(item.name, item.value, item.index) for item in truth.fields)
    return DocumentRecord(
        doc_type=truth.doc_type, source=truth.source, rules_version=1, fields=items
    )


def different(value: FieldValue) -> FieldValue:
    """A value of the same type that is certainly not ``value``."""
    if isinstance(value, Decimal):
        return Decimal("-1")
    if isinstance(value, date):
        return date(1900, 1, 1) if value != date(1900, 1, 1) else date(1901, 1, 1)
    return "ZZZ-SAI-GIA-TRI-KHONG-DUNG"
