"""Invoice checks of the records read from PDFs and scans (M15-T29, D-118).

``RecordChecks.flags`` maps the EFFECTIVE values of a record to a ``ReadInvoice``: a value counts
only when it is settled (sure, confirmed or corrected); an uncertain or rejected value is missing.
``renew_flags`` stores the flags of one record in the open transaction. ``today`` is injected, as
in ``InvoiceIndexer``. The services layer joins the index and the checks, so ``index`` never
imports ``invoices``. Nothing here logs.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import DocumentRecord, DocumentType
from docsearch.domain.document_lists import (
    AMOUNT_IN_WORDS,
    BUYER_TAX_CODE,
    CURRENCY,
    ISSUE_DATE,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch.domain.invoice import InvoiceFlag
from docsearch.index.field_rows import effective_of, is_settled_field
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.invoices.checks.base import CheckContext
from docsearch.invoices.checks.partial import ReadInvoice, check_read_invoice

_CURRENCY_RE: Final = re.compile(r"[A-Z]{3}")


def _settled_text(record: DocumentRecord, name: str) -> str | None:
    """The settled text of a field; None when missing, unsettled, rejected or blank."""
    if not is_settled_field(record, name):
        return None
    value = effective_of(record, name)
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _settled_date(record: DocumentRecord, name: str) -> date | None:
    if not is_settled_field(record, name):
        return None
    value = effective_of(record, name)
    return value if isinstance(value, date) else None


def _settled_amount(record: DocumentRecord, name: str) -> Decimal | None:
    if not is_settled_field(record, name):
        return None
    value = effective_of(record, name)
    return value if isinstance(value, Decimal) else None


def _settled_currency(record: DocumentRecord) -> str | None:
    """The settled currency when it is three upper-case letters (the form of an invoice's)."""
    text = _settled_text(record, CURRENCY)
    if text is None or _CURRENCY_RE.fullmatch(text) is None:
        return None
    return text


def read_invoice_of(record: DocumentRecord) -> ReadInvoice:
    """The values of an invoice record that are settled; every other value is None."""
    return ReadInvoice(
        seller_tax_code=_settled_text(record, SELLER_TAX_CODE),
        buyer_tax_code=_settled_text(record, BUYER_TAX_CODE),
        issue_date=_settled_date(record, ISSUE_DATE),
        currency=_settled_currency(record),
        subtotal=_settled_amount(record, SUBTOTAL),
        vat_total=_settled_amount(record, VAT_TOTAL),
        total=_settled_amount(record, TOTAL),
        total_in_words=_settled_text(record, AMOUNT_IN_WORDS),
    )


class RecordChecks:
    """The invoice checks of records. ``today`` is read only through the injected callable."""

    def __init__(self, today: Callable[[], date] = date.today) -> None:
        self._today = today

    def flags(self, record: DocumentRecord) -> tuple[InvoiceFlag, ...]:
        """The failed checks of ``record``; none for a record that is not an invoice."""
        if record.doc_type is not DocumentType.INVOICE:
            return ()
        return check_read_invoice(read_invoice_of(record), CheckContext(today=self._today()))


def renew_flags(uow: UnitOfWork, record_id: int, checks: RecordChecks) -> None:
    """Store the flags of one record from its effective values, in the open transaction."""
    stored = uow.fields.get(record_id)
    if stored is None:
        return
    uow.record_flags.replace(record_id, checks.flags(stored.record))
