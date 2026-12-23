"""Field accuracy of the contract and invoice readers (M15-T03, D-114).

``evaluate`` compares what DocSearch read (``DocumentRecord``) with what the owner or a
synthetic truth says (``ExpectedDocument``), matched by ``(name, index)``. It streams the pairs
and keeps counts only. It uses ``read.value``, never a person's answer: a correction does not
change the score. Counting rules:

- equal value → TP; different value → FP and FN; read but not expected → FP;
  expected but not read → FN;
- an expected contract or invoice with no record, or with a record of another type → every
  expected field is FN, and every field of a wrong record is FP;
- an expected ``None`` document (neither contract nor invoice) with a record → its fields are FP.

Sure scores count the TP and FP of fields read at level ``sure`` only. Document types are
counted per (group, source): expected, read and right, giving precision and recall per type.
Rates with a zero denominator are ``None``; nothing here turns "nothing read" into 1.0.
This module never imports ``docsearch_testkit``.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from docsearch.accuracy.field_eval_result import (
    ALL_FIELDS,
    FieldEvaluation,
    FieldRow,
    SourceCount,
    TypeRow,
)
from docsearch.accuracy.field_eval_tally import Tally
from docsearch.accuracy.metrics import cer, normalize_ws
from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldLevel,
    FieldValue,
    ReadField,
    RecordSource,
)

__all__ = [
    "ALL_FIELDS",
    "DocumentPair",
    "ExpectedDocument",
    "ExpectedField",
    "FieldEvaluation",
    "FieldRow",
    "SourceCount",
    "TypeRow",
    "evaluate",
    "same_value",
]

PASSAGE_NAME: str = "payment_terms"
# Payment terms are a long passage: a character error rate up to 5 % is still the same text.
PASSAGE_CER_LIMIT: float = 0.05
TAX_CODE_SUFFIX: str = "tax_code"
_TAX_CODE_DROP = str.maketrans("", "", " .-")


@dataclass(frozen=True, slots=True)
class ExpectedField:
    """A field the document really holds.

    Attributes:
        name: Lower snake case field name.
        value: The typed value.
        index: 0-based position of a repeated field.
    """

    name: str
    value: FieldValue
    index: int = 0


@dataclass(frozen=True, slots=True)
class ExpectedDocument:
    """What a document really is and holds.

    Attributes:
        doc_type: Contract or invoice; None when it is neither.
        source: Where the page text came from.
        group: Set the document belongs to, e.g. ``tuning``, ``held_out`` or ``real``.
        fields: The expected fields; empty when ``doc_type`` is None.
    """

    doc_type: DocumentType | None
    source: RecordSource
    group: str
    fields: tuple[ExpectedField, ...] = ()

    def __post_init__(self) -> None:
        if self.doc_type is None and self.fields:
            raise ValueError("a document that is neither contract nor invoice has no fields")
        keys = [(item.name, item.index) for item in self.fields]
        if len(set(keys)) != len(keys):
            raise ValueError("expected field keys must be unique within a document")


type DocumentPair = tuple[ExpectedDocument, DocumentRecord | None]


def _control_to_space(text: str) -> str:
    """Each control character (category Cc) becomes a space, as the sheet writer stores it."""
    return "".join(" " if unicodedata.category(char) == "Cc" else char for char in text)


def _fold(text: str) -> str:
    """NFC, control characters as spaces, collapsed whitespace, casefold. Accents are kept."""
    return normalize_ws(_control_to_space(unicodedata.normalize("NFC", text))).casefold()


def same_value(name: str, expected: FieldValue, read: FieldValue) -> bool:
    """Whether a read value counts as the expected one.

    Text is compared after folding; tax codes also ignore spaces, dots and dashes; the payment
    terms passage is equal when its character error rate is at most ``PASSAGE_CER_LIMIT``.
    Values of different types are never equal. Nothing else is fuzzy.
    """
    if type(expected) is not type(read):
        return False
    if not isinstance(expected, str) or not isinstance(read, str):
        return expected == read
    left, right = _fold(expected), _fold(read)
    if name.endswith(TAX_CODE_SUFFIX):
        left, right = left.translate(_TAX_CODE_DROP), right.translate(_TAX_CODE_DROP)
    if name == PASSAGE_NAME:
        return cer(left, right) <= PASSAGE_CER_LIMIT
    return left == right


def _is_sure(item: ReadField) -> bool:
    return item.level is FieldLevel.SURE


def _match_fields(tally: Tally, doc: ExpectedDocument, read_fields: tuple[ReadField, ...]) -> None:
    expected = {(item.name, item.index): item for item in doc.fields}
    read = {item.key: item for item in read_fields}
    for key in sorted(expected.keys() | read.keys()):
        name = key[0]
        want = expected.get(key)
        got = read.get(key)
        if want is not None and got is not None and same_value(name, want.value, got.value):
            tally.add(doc.group, doc.source, name, tp=1, sure=_is_sure(got))
            continue
        if got is not None:
            tally.add(doc.group, doc.source, name, fp=1, sure=_is_sure(got))
        if want is not None:
            tally.add(doc.group, doc.source, name, fn=1)


def _count_pair(tally: Tally, doc: ExpectedDocument, record: DocumentRecord | None) -> None:
    record_type = None if record is None else record.doc_type
    tally.document(doc.group, doc.source, doc.doc_type, record_type)
    if record is not None and record.doc_type is doc.doc_type:
        _match_fields(tally, doc, tuple(item.read for item in record.fields))
        return
    for expected in doc.fields:
        tally.add(doc.group, doc.source, expected.name, fn=1)
    if record is not None:
        for item in record.fields:
            tally.add(doc.group, doc.source, item.read.name, fp=1, sure=_is_sure(item.read))


def evaluate(pairs: Iterable[DocumentPair]) -> FieldEvaluation:
    """Score every (expected, record) pair; streams the pairs and keeps counts only."""
    tally = Tally()
    for doc, record in pairs:
        _count_pair(tally, doc, record)
    return tally.result()
