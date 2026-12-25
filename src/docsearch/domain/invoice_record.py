"""Refs and the detail of invoice records, PDF and scan (M15-T14, D-119).

A ref names one row of the combined invoice list. ``12`` is XML invoice 12; ``r12`` is record 12,
a PDF or a scan. The two id ranges are separate, so a bare number is never a record in the
invoice commands. ``parse_ref`` gives None for text that is no ref and for an id no row can have.
Nothing here reads the index or logs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from docsearch.domain.contract_query import ContractCopy
from docsearch.domain.document_lists import StoredDocument
from docsearch.domain.invoice import InvoiceFlag
from docsearch.domain.invoice_list import InvoiceRow, InvoiceSource

MAX_REF_ID = 2**63 - 1  # the largest id the index can store
_XML_RE = re.compile(r"[0-9]+")
_RECORD_RE = re.compile(r"[rR][0-9]+")


class RefKind(StrEnum):
    """Which id range a ref names."""

    XML = "xml"
    RECORD = "record"


@dataclass(frozen=True, slots=True)
class InvoiceRef:
    """A parsed ref: the id range and the id in it."""

    kind: RefKind
    id: int


def ref_of(row: InvoiceRow) -> str:
    """The ref of a list row: the bare id for XML, ``r`` and the record id for PDF and scan."""
    return str(row.id) if row.source is InvoiceSource.XML else f"r{row.id}"


def _digits_ok(digits: str) -> bool:
    """True when the digits name an id the index can hold (leading zeros do not count)."""
    trimmed = digits.lstrip("0") or "0"
    return len(trimmed) <= len(str(MAX_REF_ID)) and int(trimmed) <= MAX_REF_ID


def parse_ref(text: str) -> InvoiceRef | None:
    """The ref written as ``text``: digits (XML) or ``r`` and digits (record); None otherwise."""
    if _RECORD_RE.fullmatch(text):
        digits, kind = text[1:], RefKind.RECORD
    elif _XML_RE.fullmatch(text):
        digits, kind = text, RefKind.XML
    else:
        return None
    if not _digits_ok(digits):
        return None
    return InvoiceRef(kind, int(digits))


@dataclass(frozen=True, slots=True)
class InvoiceRecordDetail:
    """One PDF or scan record in full: its stored fields, its list row and its files.

    Attributes:
        stored: The record with its fields and their answers.
        row: The same values a list shows, for this record.
        path: Path of the record's file (the PDF or the scan).
        copies: The other files of the same copy group, by ID; empty when there are none.
        flags: The failed checks of the record, with their values.
        covered_by: The XML invoice that hides this record (D-119), or None.
    """

    stored: StoredDocument
    row: InvoiceRow
    path: Path
    copies: tuple[ContractCopy, ...] = ()
    flags: tuple[InvoiceFlag, ...] = ()
    covered_by: int | None = None

    @property
    def id(self) -> int:
        """The record id."""
        return self.stored.id
