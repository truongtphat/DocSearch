"""Lists, filters and totals of document records (M15-T06): domain values only, no SQL.

Each list is about one document type. The list columns come from the effective field values
(answers applied); ``LIST_FIELDS`` names the fields of each type that fill them. A type with no
entry has no list columns yet, so its records show empty cells. An invoice gets its entry in
M15-T13. An invoice's list (number, issue date, total, currency) is in M15-T28; its seller and
buyer rows are written by ``index/pdf_invoice_rows.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from docsearch.domain.document_fields import DocumentRecord, DocumentType

# Field names of the reader (lower snake case, as in ReadField.name).
TITLE = "title"
CONTRACT_NUMBER = "contract_number"
APPENDIX_OF = "appendix_of"
SIGNING_DATE = "signing_date"
START_DATE = "start_date"
END_DATE = "end_date"
DURATION = "duration"
CONTRACT_VALUE = "contract_value"
CURRENCY = "currency"
PARTY_ROLE = "party_role"
PARTY_NAME = "party_name"
PARTY_TAX_CODE = "party_tax_code"
PAYMENT_TERMS = "payment_terms"
# Invoice fields (M15-T13). The list of invoices gets its entry in M15-T27.
INVOICE_FORM = "invoice_form"
INVOICE_SERIAL = "invoice_serial"
INVOICE_NUMBER = "invoice_number"
ISSUE_DATE = "issue_date"
SELLER_NAME = "seller_name"
SELLER_TAX_CODE = "seller_tax_code"
BUYER_NAME = "buyer_name"
BUYER_TAX_CODE = "buyer_tax_code"
SUBTOTAL = "subtotal"
VAT_TOTAL = "vat_total"
TOTAL = "total"
AMOUNT_IN_WORDS = "amount_in_words"

# Fields with one value per party. Their answers are keyed by position, so an answer applies
# only while the read value is the one the person saw (M15-T10, D-116).
REPEATED_FIELDS: frozenset[str] = frozenset({PARTY_ROLE, PARTY_NAME, PARTY_TAX_CODE})

# Largest absolute amount a list value or a list filter may take (below 10**15). Its minor units
# fit SQLite's 64-bit integers many times over, so the totals never overflow.
MAX_ABS_AMOUNT = Decimal(10) ** 15


class ListSort(StrEnum):
    """Order of a document list. NULLs come last in every order; the record id breaks ties."""

    DATE_DESC = "date_desc"
    DATE_ASC = "date_asc"
    VALUE_DESC = "value_desc"
    VALUE_ASC = "value_asc"
    END_ASC = "end_asc"


class ReadOutcome(StrEnum):
    """What a read of a file gave. Stored in ``field_reads.outcome``: never rename a value."""

    RECORD = "record"
    NONE = "none"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ListFields:
    """Which reader field fills each list column of a document type.

    Attributes:
        title, number, main_date, end_date, value, currency: Field names of the reader; None
            leaves the column empty (invoices have no title or end date).
        party_name, party_tax_code: Field names of the repeated party fields; None when the
            type has no repeated parties (an invoice's parties are its seller and buyer fields).
    """

    title: str | None
    number: str
    main_date: str
    end_date: str | None
    value: str
    currency: str
    party_name: str | None
    party_tax_code: str | None


CONTRACT_LIST_FIELDS = ListFields(
    title=TITLE,
    number=CONTRACT_NUMBER,
    main_date=SIGNING_DATE,
    end_date=END_DATE,
    value=CONTRACT_VALUE,
    currency=CURRENCY,
    party_name=PARTY_NAME,
    party_tax_code=PARTY_TAX_CODE,
)

INVOICE_LIST_FIELDS = ListFields(
    title=None,
    number=INVOICE_NUMBER,
    main_date=ISSUE_DATE,
    end_date=None,
    value=TOTAL,
    currency=CURRENCY,
    party_name=None,
    party_tax_code=None,
)

LIST_FIELDS: MappingProxyType[DocumentType, ListFields] = MappingProxyType(
    {DocumentType.CONTRACT: CONTRACT_LIST_FIELDS, DocumentType.INVOICE: INVOICE_LIST_FIELDS}
)


@dataclass(frozen=True, slots=True)
class DocumentCriteria:
    """Filters of a document list. Every filter is optional; all given ones must match.

    Attributes:
        doc_type: The type listed; the lists never mix types.
        party: Part of a party name, accents and case ignored; the same party must also match
            ``tax_code`` when both are given.
        tax_code: Tax code of a party, spaces ignored.
        date_from, date_to: Main date (signing date) range, both inclusive.
        end_from, end_to: End date range, both inclusive.
        value_min, value_max: Value range, both inclusive.
        currency: Currency code.
        needs_checking: Only records with a field still to check.
    """

    doc_type: DocumentType = DocumentType.CONTRACT
    party: str | None = None
    tax_code: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    end_from: date | None = None
    end_to: date | None = None
    value_min: Decimal | None = None
    value_max: Decimal | None = None
    currency: str | None = None
    needs_checking: bool = False


@dataclass(frozen=True, slots=True)
class DocumentSummary:
    """One row of a document list. Values are the effective values (answers applied).

    Attributes:
        value_settled: True when the value may enter totals.
        check_count: Fields still to check; 0 when all are read sure or answered.
        copies: How many other records of the whole index are copies of this one (0 = none),
            also when a filter hides them (M15-T22).
    """

    id: int
    file_id: int
    doc_type: DocumentType
    title: str | None
    number: str | None
    main_date: date | None
    end_date: date | None
    currency: str | None
    value: Decimal | None
    value_settled: bool
    check_count: int
    copies: int = 0


@dataclass(frozen=True, slots=True)
class DocumentTotals:
    """Totals of one currency. Only settled values are summed; a contract counts once.

    Attributes:
        currency: Currency code.
        count: Contracts whose settled value is in ``total``.
        total: Exact sum of the settled values, each contract once.
        to_check: Contracts with a value in this currency that is not settled yet.
        copies: Records with a value in this currency left out of the sums because a copy of
            the same contract counts for them (M15-T22).
    """

    currency: str
    count: int
    total: Decimal
    to_check: int
    copies: int = 0


@dataclass(frozen=True, slots=True)
class StoredDocument:
    """A stored record with its file. ``record`` carries the answers applied to the read values.

    Attributes:
        id: Record id.
        file_id: The file the record describes.
        content_hash: The file's content hash when it was read.
        record: The record, fields with their answers.
    """

    id: int
    file_id: int
    content_hash: str
    record: DocumentRecord


@dataclass(frozen=True, slots=True)
class UnreadFile:
    """A file that has to be read again: new, changed content, or read by older rules.

    Attributes:
        file_id: The file id.
        content_hash: The content hash the file has now.
    """

    file_id: int
    content_hash: str
