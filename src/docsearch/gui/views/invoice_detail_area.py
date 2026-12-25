"""The detail under the Invoices list (M15-T36): the XML invoice's pane, or the pane of a PDF or
scan record, one at a time, and the page pane beside a record.

The stack shows the record's pane while a PDF or scan is selected and the XML pane otherwise (its
hint when nothing is selected). The page pane is built here with its own :class:`PassageViewModel`
(one shared with the Contracts screen would show the page of the other screen); the page places it
beside the list (see ``invoices_page``) and shows it only while a record is selected.
"""

from __future__ import annotations

from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import INVOICE_PASSAGE_PANE
from docsearch.gui.viewmodels.invoice_record_views import InvoiceRecordView
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.invoice_detail import InvoiceDetailPane
from docsearch.gui.views.invoice_record_pane import InvoiceRecordPane
from docsearch.gui.views.passage_pane import PassagePane


class InvoiceDetailArea(QWidget):
    """The XML pane and the record pane in a stack, and the page pane of a record (or None)."""

    def __init__(
        self,
        vm: InvoicesViewModel,
        catalog: Catalog,
        passage: PassageViewModel | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self.xml = InvoiceDetailPane(vm, catalog, self)
        self.record = InvoiceRecordPane(vm, catalog, self)
        self.pane: PassagePane | None = None
        if passage is not None:
            self.pane = PassagePane(
                passage, catalog, vm.passage_of, self, object_name=INVOICE_PASSAGE_PANE
            )
            self.record.field_chosen.connect(self.pane.choose)
        self._stack = QStackedWidget(self)
        self._stack.addWidget(self.xml)
        self._stack.addWidget(self.record)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self._stack)

    @property
    def shows_record(self) -> bool:
        """True while a PDF or scan record is selected (its pane and its page are shown)."""
        return isinstance(self._vm.selected, InvoiceRecordView)

    def apply_texts(self) -> None:
        """The texts of both panes, in the language now set."""
        self.xml.apply_texts()
        self.record.apply_texts()

    def redraw(self) -> None:
        """Draw both panes from the view model and show the one of the selection."""
        self.xml.redraw()
        self.record.redraw()
        self._stack.setCurrentWidget(self.record if self.shows_record else self.xml)

    def focus_chain(self) -> list[QWidget]:
        """The Tab stops below the list: the XML buttons, the record's pane, then its page."""
        xml_buttons = [self.xml.open_pdf_button, self.xml.open_xml_button, self.xml.folder_button]
        page = [] if self.pane is None else list(self.pane.focus_chain())
        return [*xml_buttons, *self.record.focus_chain(), *page]

    def dispose(self) -> None:
        """Stop the page pane's loading; the panes hold no subscription of their own."""
        if self.pane is not None:
            self.pane.dispose()
