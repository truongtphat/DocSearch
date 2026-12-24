"""Truth sidecar of the fields of a generated document (M15-T02, D-114).

``doc.name + ".fields.json"`` lists the fields a document really holds: the name, the typed
value, the passage exactly as written, the page where it starts and the index of a repeated
field. A value keeps its type: ``{"kind": "text" | "date" | "decimal", "value": "<string>"}``;
decimals and ISO dates are strings, never JSON numbers. The file is UTF-8, NFC, sorted keys,
indent 2, LF, with a final newline. Shared by the contract and the invoice layouts.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from docsearch.domain.document_fields import DocumentType, FieldValue, RecordSource
from docsearch.text.normalize import to_nfc

FIELDS_SUFFIX: Final = ".fields.json"

CONTRACT_NUMBER: Final = "contract_number"
TITLE: Final = "title"
SIGNING_DATE: Final = "signing_date"
START_DATE: Final = "start_date"
END_DATE: Final = "end_date"
DURATION: Final = "duration"
PARTY_ROLE: Final = "party_role"
PARTY_NAME: Final = "party_name"
PARTY_TAX_CODE: Final = "party_tax_code"
CONTRACT_VALUE: Final = "contract_value"
CURRENCY: Final = "currency"
PAYMENT_TERMS: Final = "payment_terms"
APPENDIX_OF: Final = "appendix_of"
INVOICE_FORM: Final = "invoice_form"
INVOICE_SERIAL: Final = "invoice_serial"
INVOICE_NUMBER: Final = "invoice_number"
ISSUE_DATE: Final = "issue_date"
SELLER_NAME: Final = "seller_name"
SELLER_TAX_CODE: Final = "seller_tax_code"
BUYER_NAME: Final = "buyer_name"
BUYER_TAX_CODE: Final = "buyer_tax_code"
SUBTOTAL: Final = "subtotal"
VAT_TOTAL: Final = "vat_total"
TOTAL: Final = "total"
AMOUNT_IN_WORDS: Final = "amount_in_words"

# Field name -> value kind. The vocabulary is shared by every layout; add a name here first.
FIELD_KINDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        CONTRACT_NUMBER: "text",
        TITLE: "text",
        SIGNING_DATE: "date",
        START_DATE: "date",
        END_DATE: "date",
        DURATION: "text",
        PARTY_ROLE: "text",
        PARTY_NAME: "text",
        PARTY_TAX_CODE: "text",
        CONTRACT_VALUE: "decimal",
        CURRENCY: "text",
        PAYMENT_TERMS: "text",
        APPENDIX_OF: "text",
        INVOICE_FORM: "text",
        INVOICE_SERIAL: "text",
        INVOICE_NUMBER: "text",
        ISSUE_DATE: "date",
        SELLER_NAME: "text",
        SELLER_TAX_CODE: "text",
        BUYER_NAME: "text",
        BUYER_TAX_CODE: "text",
        SUBTOTAL: "decimal",
        VAT_TOTAL: "decimal",
        TOTAL: "decimal",
        AMOUNT_IN_WORDS: "text",
    }
)


class Split(StrEnum):
    """Tuning families may be used to write rules; held-out families only measure.

    Gate families (M15-T21) are measured once, at the milestone gate, and are written only
    when asked for.
    """

    TUNING = "tuning"
    HELD_OUT = "held_out"
    GATE = "gate"


def value_kind(value: object) -> str:
    """Return ``text``, ``date`` or ``decimal``; refuse anything else."""
    if isinstance(value, datetime):
        raise ValueError("date value must be a date, not a datetime")
    if isinstance(value, date):
        return "date"
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("amount must be a finite Decimal")
        return "decimal"
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("text value must not be blank")
        return "text"
    raise ValueError("value must be text, a date or a Decimal")


@dataclass(frozen=True, slots=True)
class TruthField:
    """One field of a document as it really is.

    Attributes:
        name: A name of ``FIELD_KINDS``.
        value: The typed value; its type must match the name.
        raw: The passage as written in the document.
        page: 1-based page where the passage starts (always 1 for Word).
        index: 0-based position of a repeated field (party 0, party 1).
    """

    name: str
    value: FieldValue
    raw: str
    page: int
    index: int = 0

    def __post_init__(self) -> None:
        if self.name not in FIELD_KINDS:
            raise ValueError(f"unknown field name {self.name!r}")
        if value_kind(self.value) != FIELD_KINDS[self.name]:
            raise ValueError(f"value of field {self.name!r} has the wrong type")
        if not self.raw.strip():
            raise ValueError("raw passage must not be blank")
        if self.page < 1 or self.index < 0:
            raise ValueError("page must be 1 or more and index 0 or more")


@dataclass(frozen=True, slots=True)
class FieldTruth:
    """The truth of one document.

    Attributes:
        file: Path relative to the set root, with ``/`` separators.
        doc_type: Contract or invoice; None for a document that is neither.
        family: Family identifier, e.g. ``sale``.
        split: Tuning or held out.
        source: Where the text came from (text layer, scan or Word).
        fields: The fields; a document that is not a contract has none.
    """

    file: str
    doc_type: DocumentType | None
    family: str
    split: Split
    source: RecordSource
    fields: tuple[TruthField, ...]

    def __post_init__(self) -> None:
        if self.doc_type is None and self.fields:
            raise ValueError("a document that is not a contract or invoice has no fields")
        keys = [(item.name, item.index) for item in self.fields]
        if len(set(keys)) != len(keys):
            raise ValueError("field keys must be unique within a document")


def fields_path(doc: Path) -> Path:
    """Return the sidecar path of ``doc``."""
    return doc.with_name(doc.name + FIELDS_SUFFIX)


def _value_text(value: FieldValue) -> str:
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _value_to_json(value: FieldValue) -> dict[str, str]:
    return {"kind": value_kind(value), "value": _value_text(value)}


def _value_from_json(data: Mapping[str, Any]) -> FieldValue:
    kind, text = str(data["kind"]), str(data["value"])
    if kind == "text":
        return text
    if kind == "date":
        return date.fromisoformat(text)
    if kind == "decimal":
        return Decimal(text)
    raise ValueError("unknown value kind")


def _field_to_json(item: TruthField) -> dict[str, Any]:
    return {
        "name": item.name,
        "index": item.index,
        "page": item.page,
        "raw": item.raw,
        "value": _value_to_json(item.value),
    }


def _field_from_json(data: Mapping[str, Any]) -> TruthField:
    return TruthField(
        name=str(data["name"]),
        value=_value_from_json(data["value"]),
        raw=str(data["raw"]),
        page=int(data["page"]),
        index=int(data["index"]),
    )


def write_fields(doc: Path, truth: FieldTruth) -> None:
    """Write the sidecar of ``doc`` in the canonical form (NFC, sorted keys, LF)."""
    payload = {
        "file": truth.file,
        "doc_type": None if truth.doc_type is None else str(truth.doc_type),
        "family": truth.family,
        "split": str(truth.split),
        "source": str(truth.source),
        "fields": [_field_to_json(item) for item in truth.fields],
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    fields_path(doc).write_bytes(to_nfc(text).encode("utf-8"))


def read_fields(doc: Path) -> FieldTruth:
    """Read the sidecar of ``doc``."""
    data: dict[str, Any] = json.loads(fields_path(doc).read_text(encoding="utf-8"))
    doc_type = data["doc_type"]
    return FieldTruth(
        file=str(data["file"]),
        doc_type=None if doc_type is None else DocumentType(doc_type),
        family=str(data["family"]),
        split=Split(data["split"]),
        source=RecordSource(data["source"]),
        fields=tuple(_field_from_json(item) for item in data["fields"]),
    )


def iter_fields(root: Path) -> Iterator[tuple[Path, FieldTruth]]:
    """Yield ``(document path, truth)`` for every sidecar under ``root``, sorted by path."""
    for sidecar in sorted(root.rglob("*" + FIELDS_SUFFIX)):
        doc = sidecar.with_name(sidecar.name[: -len(FIELDS_SUFFIX)])
        yield doc, read_fields(doc)
