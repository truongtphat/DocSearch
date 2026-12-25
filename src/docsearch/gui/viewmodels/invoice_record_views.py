"""A PDF or scan invoice record in full, as the invoices view shows it (M15-T34).

The record's fields are read with the contracts' field views (the answers are the same); only the
catalog prefix of their names differs: ``invoices.read_*``, because ``invoices.field_subtotal`` and
``invoices.field_total`` are the XML detail's texts. Flags are plain sentences, as for XML. Nothing
is computed or summed here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from docsearch.domain.invoice_record import InvoiceRecordDetail, ref_of
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.field_views import FieldView, currency_of, field_view
from docsearch.gui.viewmodels.invoice_text import flag_sentence
from docsearch.gui.viewmodels.invoice_views import number_text_of, source_key_of

RECORD_LABEL_PREFIX: Final = "invoices.read_"


@dataclass(frozen=True, slots=True)
class InvoiceRecordView:
    """One record in full: its ref, its file, its check state, its copies and every field.

    ``flags`` are plain sentences of the failed checks; ``copies`` are the paths of the other files
    of the same copy group.
    """

    id: int
    ref: str
    number_text: str
    source_key: str
    file_name: str
    path: str
    settled: bool
    to_check: int
    flags: tuple[str, ...]
    copies: tuple[str, ...]
    fields: tuple[FieldView, ...]

    @property
    def can_open_pdf(self) -> bool:
        """A record is its own PDF or scan, so its file can always be opened."""
        return True


def record_view(detail: InvoiceRecordDetail, catalog: Catalog) -> InvoiceRecordView:
    """The whole record as the view shows it."""
    row = detail.row
    record = detail.stored.record
    currency = currency_of(record)
    return InvoiceRecordView(
        id=detail.id,
        ref=ref_of(row),
        number_text=number_text_of(row.form, row.serial, row.number),
        source_key=source_key_of(row.source),
        file_name=detail.path.name,
        path=str(detail.path),
        settled=row.settled,
        to_check=row.check_count,
        flags=tuple(flag_sentence(catalog, flag, currency=currency) for flag in detail.flags),
        copies=tuple(str(copy.path) for copy in detail.copies),
        fields=tuple(
            field_view(field, currency, catalog, label_prefix=RECORD_LABEL_PREFIX)
            for field in record.fields
        ),
    )
