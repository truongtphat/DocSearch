"""The detail pane of a PDF or scan invoice (M15-T36): the record's header, fields and answers.

The pane is the shared :class:`RecordDetailPane` (M15-T23): the same fields, answers, keys, focus
rules and refusals as the Contracts screen. Its words and object names are the invoices' own; the
answer words are the same catalog keys. :class:`RecordAnswers` shows the Invoices view model's
selected record to the pane, and nothing else: an XML invoice is not a record and shows no fields.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtWidgets import QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_RECORD_CONFIRM,
    INVOICE_RECORD_CORRECT,
    INVOICE_RECORD_CORRECTION,
    INVOICE_RECORD_FIELDS,
    INVOICE_RECORD_REJECT,
    INVOICE_RECORD_UNDO,
)
from docsearch.gui.viewmodels.contract_ports import FieldKey
from docsearch.gui.viewmodels.invoice_record_views import InvoiceRecordView
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.answer_bar import BarNames, BarTexts
from docsearch.gui.views.invoice_record_header import InvoiceRecordHeader
from docsearch.gui.views.record_detail_pane import RecordDetailPane
from docsearch.gui.views.record_pane_types import PaneNames, PaneTexts

RECORD_TEXTS: Final = PaneTexts(
    a11y_detail="invoices.a11y_record",
    a11y_fields="invoices.a11y_record_fields",
    label_fields="invoices.label_record_fields",
    detail_hint="invoices.detail_hint",
    keys_hint="contracts.keys_hint",
    bar_none="contracts.bar_none",
    bar_chosen="contracts.bar_chosen",
    bar=BarTexts(
        correct_label="contracts.correct_label",
        correct_hint="contracts.correct_hint",
        a11y_correct="contracts.a11y_correct",
    ),
)
RECORD_NAMES: Final = PaneNames(
    fields=INVOICE_RECORD_FIELDS,
    bar=BarNames(
        confirm=INVOICE_RECORD_CONFIRM,
        correct=INVOICE_RECORD_CORRECT,
        reject=INVOICE_RECORD_REJECT,
        undo=INVOICE_RECORD_UNDO,
        correction=INVOICE_RECORD_CORRECTION,
    ),
)


class RecordAnswers:
    """The selected PDF or scan record of the Invoices view model, and its four answers.

    An XML invoice is not a record: while one is selected, ``selected`` is None and the answers do
    nothing (the buttons are off, the pane is hidden).
    """

    def __init__(self, vm: InvoicesViewModel) -> None:
        self._vm = vm

    @property
    def selected(self) -> InvoiceRecordView | None:
        """The record in full, or None when no record is selected."""
        view = self._vm.selected
        return view if isinstance(view, InvoiceRecordView) else None

    @property
    def answering(self) -> bool:
        """True while an answer runs."""
        return self._vm.answering

    @property
    def answer_error(self) -> str | None:
        """The catalog key of the refusal of the last answer, or None."""
        return self._vm.answer_error

    @property
    def answer_error_key(self) -> FieldKey | None:
        """The field the refusal is about, or None."""
        return self._vm.answer_error_key

    def confirm(self, key: FieldKey) -> None:
        """Confirm the field."""
        self._vm.confirm(key)

    def correct(self, key: FieldKey, text: str) -> None:
        """Save a corrected value for the field."""
        self._vm.correct(key, text)

    def reject(self, key: FieldKey) -> None:
        """Reject the field."""
        self._vm.reject(key)

    def undo(self, key: FieldKey) -> None:
        """Undo the last answer to the field."""
        self._vm.undo(key)


def _record_header(catalog: Catalog, parent: QWidget) -> InvoiceRecordHeader:
    return InvoiceRecordHeader(catalog, parent)


class InvoiceRecordPane(RecordDetailPane[InvoiceRecordView]):
    """The selected PDF or scan invoice in full, its fields, and the answers to the chosen one."""

    def __init__(
        self, vm: InvoicesViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(
            RecordAnswers(vm),
            catalog,
            texts=RECORD_TEXTS,
            names=RECORD_NAMES,
            header_factory=_record_header,
            open_file=vm.open_pdf,
            show_in_folder=vm.show_in_folder,
            parent=parent,
        )
