"""The side row of an invoice read from a PDF or a scan (M15-T28, D-116, D-117, D-118).

Each ``document_records`` row of type invoice has one ``invoice_records`` row: the identity of
the invoice (serial, number, seller and buyer), its subtotal and VAT, and ``settled``. The values
come from the EFFECTIVE values of the record (answers applied), so an answer renews the row in
the same transaction (``sync_side``). Without a proven identity an amount is never settled, so it
never enters a total. The copy key of an invoice is a digest of its serial key, number key and
seller tax key. Nothing here logs: names, numbers and amounts are private.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from docsearch.domain.document_fields import DocumentRecord, DocumentType
from docsearch.domain.document_lists import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    VAT_TOTAL,
    ListFields,
)
from docsearch.index.field_rows import (
    ListColumns,
    PartyRow,
    effective_of,
    is_settled_field,
    minor_of,
    party_rows,
)
from docsearch.index.invoice_keys import number_key, serial_key, strip_tax_code

SIDE_COLUMNS: tuple[str, ...] = (
    "form",
    "serial",
    "serial_key",
    "number_key",
    "seller_name",
    "seller_key",
    "seller_tax_code",
    "seller_tax_key",
    "seller_tax_settled",
    "buyer_name",
    "buyer_key",
    "buyer_tax_code",
    "buyer_tax_key",
    "subtotal",
    "subtotal_minor",
    "vat_total",
    "vat_minor",
    "settled",
)
_INSERT_SIDE = (
    "INSERT INTO invoice_records (record_id, "
    f"{', '.join(SIDE_COLUMNS)}) VALUES ({', '.join('?' for _ in range(len(SIDE_COLUMNS) + 1))})"
)
_SELECT_SIDE = f"SELECT {', '.join(SIDE_COLUMNS)} FROM invoice_records WHERE record_id = ?"
_DELETE_SIDE = "DELETE FROM invoice_records WHERE record_id = ?"


@dataclass(frozen=True, slots=True)
class InvoiceSide:
    """The side row of one invoice record. Keys are None when the value is missing.

    Attributes:
        settled: Serial, number, seller tax code (present), total, currency, and a subtotal or
            VAT that is there are all settled. ``seller_tax_settled`` is kept apart.
        seller_tax_settled: The seller tax code is there and settled.
    """

    form: str | None
    serial: str | None
    serial_key: str | None
    number_key: str | None
    seller_name: str | None
    seller_key: str | None
    seller_tax_code: str | None
    seller_tax_key: str | None
    seller_tax_settled: bool
    buyer_name: str | None
    buyer_key: str | None
    buyer_tax_code: str | None
    buyer_tax_key: str | None
    subtotal: Decimal | None
    vat_total: Decimal | None
    settled: bool

    def values(self) -> tuple[object, ...]:
        """The column values in ``SIDE_COLUMNS`` order (flags as 0 or 1, amounts as text)."""
        return (
            self.form,
            self.serial,
            self.serial_key,
            self.number_key,
            self.seller_name,
            self.seller_key,
            self.seller_tax_code,
            self.seller_tax_key,
            int(self.seller_tax_settled),
            self.buyer_name,
            self.buyer_key,
            self.buyer_tax_code,
            self.buyer_tax_key,
            None if self.subtotal is None else str(self.subtotal),
            None if self.subtotal is None else minor_of(self.subtotal),
            None if self.vat_total is None else str(self.vat_total),
            None if self.vat_total is None else minor_of(self.vat_total),
            int(self.settled),
        )


def _text(record: DocumentRecord, name: str) -> str | None:
    """The effective text of a field; None when missing, rejected, blank or not text."""
    value = effective_of(record, name)
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _amount(record: DocumentRecord, name: str) -> Decimal | None:
    value = effective_of(record, name)
    return value if isinstance(value, Decimal) else None


def _amount_settled(record: DocumentRecord, name: str, value: Decimal | None) -> bool:
    """An absent amount is fine; a present one must be settled and have minor units."""
    if value is None:
        return True
    return is_settled_field(record, name) and minor_of(value) is not None


def _folded(name: str | None, fold: Callable[[str], str]) -> str | None:
    return None if name is None else fold(name.strip())


def invoice_side(
    record: DocumentRecord, columns: ListColumns, fold: Callable[[str], str]
) -> InvoiceSide:
    """The side row of an invoice record, from its effective values and list columns."""
    serial = _text(record, INVOICE_SERIAL)
    seller_tax_code = _text(record, SELLER_TAX_CODE)
    seller_tax_key = strip_tax_code(seller_tax_code)
    seller_tax_settled = seller_tax_key is not None and is_settled_field(record, SELLER_TAX_CODE)
    subtotal = _amount(record, SUBTOTAL)
    vat_total = _amount(record, VAT_TOTAL)
    identity = (
        serial is not None
        and is_settled_field(record, INVOICE_SERIAL)
        and columns.number is not None
        and is_settled_field(record, INVOICE_NUMBER)
    )
    settled = (
        identity
        and seller_tax_key is not None
        and columns.value_settled
        and _amount_settled(record, SUBTOTAL, subtotal)
        and _amount_settled(record, VAT_TOTAL, vat_total)
    )
    seller_name = _text(record, SELLER_NAME)
    buyer_name = _text(record, BUYER_NAME)
    buyer_tax_code = _text(record, BUYER_TAX_CODE)
    return InvoiceSide(
        form=_text(record, INVOICE_FORM),
        serial=serial,
        serial_key=serial_key(serial),
        number_key=number_key(columns.number),
        seller_name=seller_name,
        seller_key=_folded(seller_name, fold),
        seller_tax_code=seller_tax_code,
        seller_tax_key=seller_tax_key,
        seller_tax_settled=seller_tax_settled,
        buyer_name=buyer_name,
        buyer_key=_folded(buyer_name, fold),
        buyer_tax_code=buyer_tax_code,
        buyer_tax_key=strip_tax_code(buyer_tax_code),
        subtotal=subtotal,
        vat_total=vat_total,
        settled=settled,
    )


def invoice_party_rows(side: InvoiceSide) -> tuple[PartyRow, ...]:
    """The parties of an invoice: seller at position 0, buyer at 1; a missing one has no row."""
    rows: list[PartyRow] = []
    for position, name_key, tax_key in (
        (0, side.seller_key, side.seller_tax_key),
        (1, side.buyer_key, side.buyer_tax_key),
    ):
        if name_key is not None or tax_key is not None:
            rows.append(PartyRow(position, name_key, tax_key))
    return tuple(rows)


def invoice_side_of(
    record: DocumentRecord, columns: ListColumns, fold: Callable[[str], str]
) -> InvoiceSide | None:
    """The side of an invoice record, computed once for the caller; None for any other type."""
    if record.doc_type is not DocumentType.INVOICE:
        return None
    return invoice_side(record, columns, fold)


def record_parties(
    record: DocumentRecord,
    fields: ListFields | None,
    side: InvoiceSide | None,
    fold: Callable[[str], str],
) -> tuple[PartyRow, ...]:
    """The ``document_parties`` rows of a record: an invoice's seller and buyer, or a contract's.

    ``side`` is the invoice side from :func:`invoice_side_of` (None for a contract).
    """
    if side is not None:
        return invoice_party_rows(side)
    return party_rows(record, fields, fold)


def invoice_copy_key(side: InvoiceSide) -> str | None:
    """Digest of serial key, number key and seller tax key; None when one of them is missing.

    The total is not part of it: two readings of one invoice may differ in it.
    """
    if side.serial_key is None or side.number_key is None or side.seller_tax_key is None:
        return None
    parts = ["invoice", side.serial_key, side.number_key, side.seller_tax_key]
    text = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sync_side(conn: sqlite3.Connection, record_id: int, side: InvoiceSide | None) -> bool:
    """Store the side row of an invoice record when it differs; True when it changed.

    Runs in the caller's transaction. ``side`` is None for a contract, which has no side row.
    """
    if side is None:
        return False
    values = side.values()
    old = conn.execute(_SELECT_SIDE, (record_id,)).fetchone()
    if old is not None and tuple(old) == values:
        return False
    conn.execute(_DELETE_SIDE, (record_id,))
    conn.execute(_INSERT_SIDE, (record_id, *values))
    return True
