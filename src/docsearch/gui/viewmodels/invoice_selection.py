"""The selected invoice of the invoices view, read in full on the runner (M13-T10, M15-T34).

The selection is a ref (``12`` an XML invoice, ``r12`` a PDF or scan record): the ref is what the
view passes, never a bare number. A read that finishes after a newer selection has started is
dropped (generation number). An invoice that no longer exists clears the selection and asks the
view model to read the list again. Failures reach the view model through the ``error`` callback;
nothing here raises.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import DocumentField, ReadField
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import InvoiceRecordDetail, InvoiceRef, RefKind
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.invoice_ports import InvoiceListSource
from docsearch.gui.viewmodels.invoice_record_views import InvoiceRecordView, record_view
from docsearch.gui.viewmodels.invoice_views import InvoiceDetailView, detail_view

ERROR_READ: Final = "invoices.error_read"
ERROR_GONE: Final = "invoices.error_gone"

type InvoiceDetailAny = InvoiceDetail | InvoiceRecordDetail
type InvoiceViewAny = InvoiceDetailView | InvoiceRecordView


@dataclass(frozen=True, slots=True)
class _Shown:
    """The result of a detail read: None inside when the invoice no longer exists."""

    detail: InvoiceDetailAny | None


class InvoiceSelection:
    """One invoice at a time: its ref, the detail as read, and its view."""

    def __init__(
        self,
        source: InvoiceListSource,
        catalog: Catalog,
        runner: Runner,
        *,
        error: Callable[[str | None], None],
        gone: Callable[[], None],
        publish: Callable[[], None],
    ) -> None:
        self._source = source
        self._catalog = catalog
        self._runner = runner
        self._error = error
        self._gone = gone
        self._publish = publish
        self._generation = 0
        self._ref: InvoiceRef | None = None
        self._detail: InvoiceDetailAny | None = None
        self._view: InvoiceViewAny | None = None

    @property
    def ref(self) -> InvoiceRef | None:
        """The ref of the selected invoice, or None."""
        return self._ref

    @property
    def record_id(self) -> int | None:
        """The record id of the selection when it is a PDF or scan record; otherwise None."""
        if self._ref is None or self._ref.kind is not RefKind.RECORD:
            return None
        return self._ref.id

    @property
    def detail(self) -> InvoiceDetailAny | None:
        """The selected invoice as last read, or None."""
        return self._detail

    @property
    def view(self) -> InvoiceViewAny | None:
        """The selected invoice in full, as the view shows it, or None."""
        return self._view

    def select(self, ref: InvoiceRef | None) -> None:
        """Select an invoice and read it; None clears the selection."""
        self._ref = ref
        if ref is None:
            self._generation += 1
            self._drop()
            self._publish()
            return
        self.load(ref)

    def load_record(self, record_id: int) -> None:
        """Read the record ``record_id`` again (the selection keeps its ref)."""
        self.load(InvoiceRef(RefKind.RECORD, record_id))

    def load(self, ref: InvoiceRef) -> None:
        """Read ``ref`` again; a result that a newer read has overtaken is dropped."""
        self._generation += 1
        generation = self._generation
        self._runner(
            lambda: guarded(lambda: _Shown(self._show(ref))),
            lambda result: self._apply(generation, result),
        )

    def _show(self, ref: InvoiceRef) -> InvoiceDetailAny | None:
        if ref.kind is RefKind.XML:
            return self._source.show_xml(ref.id)
        return self._source.show_record(ref.id)

    def field(self, key: FieldKey) -> DocumentField | None:
        """The field of the selected record as on screen; None for an XML invoice or no field."""
        record_id = self.record_id
        if not isinstance(self._detail, InvoiceRecordDetail) or self._detail.id != record_id:
            return None
        return self._detail.stored.record.get(key[0], key[1])

    def read_field(self, key: FieldKey) -> ReadField | None:
        """The read field behind the field as on screen, or None (the passage pane)."""
        field = self.field(key)
        return None if field is None else field.read

    @property
    def path(self) -> Path | None:
        """The file of the selected record as last read, or None."""
        if not isinstance(self._detail, InvoiceRecordDetail) or self._detail.id != self.record_id:
            return None
        return self._detail.path

    def _apply(self, generation: int, result: _Shown | None) -> None:
        if generation != self._generation:
            return
        if result is None:
            self._drop()
            self._error(ERROR_READ)
        elif result.detail is None:
            self._drop()
            self._error(ERROR_GONE)
            self._publish()
            self._gone()
            return
        else:
            self._detail = result.detail
            self._view = _view_of(result.detail, self._catalog)
            self._error(None)
        self._publish()

    def _drop(self) -> None:
        self._ref = None
        self._detail = None
        self._view = None


def _view_of(detail: InvoiceDetailAny, catalog: Catalog) -> InvoiceViewAny:
    if isinstance(detail, InvoiceRecordDetail):
        return record_view(detail, catalog)
    return detail_view(detail, catalog)


def pdf_path_of(detail: InvoiceDetailAny | None) -> Path | None:
    """The file "Open PDF" opens: the linked PDF of an XML invoice, or the file of a record."""
    if isinstance(detail, InvoiceRecordDetail):
        return detail.path
    if isinstance(detail, InvoiceDetail):
        return detail.pdf_path
    return None


def xml_path_of(detail: InvoiceDetailAny | None) -> Path | None:
    """The XML file of an XML invoice; None for a record or no selection."""
    return detail.xml_path if isinstance(detail, InvoiceDetail) else None


def folder_path_of(detail: InvoiceDetailAny | None) -> Path | None:
    """The file "Show in folder" selects: the XML of an XML invoice, or the file of a record."""
    if isinstance(detail, InvoiceRecordDetail):
        return detail.path
    return xml_path_of(detail)
