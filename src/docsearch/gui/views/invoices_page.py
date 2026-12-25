"""The Invoices tab of the main window (M13-T11, M15-T36): the filters, the list, the totals, the
paging, the detail under the list and the Excel export, drawn from :class:`InvoicesViewModel`.

Top to bottom: the filter row (its folded panel below it), then a vertical splitter with the list
card (table, totals, paging) above the detail. The detail is an XML invoice's pane or a PDF or scan
record's pane (with its header, its fields and its answers); a record also has the page beside it,
to the right of the list, as on the Contracts screen. Views hold no rule: the view model decides
what is shown, what a filter means and what an export writes. The page reads the index only the
first time the tab is shown. Every visible text comes from the catalog and is set again on a
language change; the selection and the scroll position survive a redraw.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import QModelIndex, QPoint, Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QAbstractItemView, QLabel, QSplitter, QVBoxLayout, QWidget

from docsearch.domain.invoice_record import parse_ref
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import INVOICE_EXPORT, INVOICE_NEXT, INVOICE_PREV, named
from docsearch.gui.viewmodels.invoice_views import InvoiceDetailView
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.invoice_actions import ChooseFile, InvoiceMenu, ask_export_target
from docsearch.gui.views.invoice_detail_area import InvoiceDetailArea
from docsearch.gui.views.invoice_filter_panel import InvoiceFilterPanel
from docsearch.gui.views.invoice_layout import chain_focus, filter_card, list_card, paging_row
from docsearch.gui.views.invoice_messages import PageMessage
from docsearch.gui.views.invoice_table import InvoiceListModel, InvoiceTableView, totals_text
from docsearch.gui.views.page_pane_layout import beside_pane, default_split, record_split
from docsearch.gui.widgets.buttons import ActionButton, Variant

LIST_STRETCH: Final = 6  # the list takes about 60 % of the height, the detail the rest
DETAIL_STRETCH: Final = 4


class InvoicesPage(QWidget):
    """The Invoices tab: filters, list, totals, paging, detail, page beside a record, export."""

    def __init__(
        self,
        vm: InvoicesViewModel,
        catalog: Catalog,
        *,
        choose_file: ChooseFile | None = None,
        passage: PassageViewModel | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._choose: ChooseFile = choose_file or (lambda host: ask_export_target(host, catalog))
        self._loaded = False
        self._redrawing = False
        self._passage = passage
        self._columns: QSplitter | None = None
        self._split_set = False
        self._record_split_set = False
        self._build_widgets()
        self._build_layout()
        self._wire()
        self._unsubscribe = vm.subscribe(self.redraw)
        self._unsubscribe_texts = catalog.subscribe(self.apply_texts)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._model = InvoiceListModel(self._catalog, self)
        self.table = InvoiceTableView(self._model, self)
        self.export_button = named(
            ActionButton(variant=Variant.SECONDARY, parent=self), INVOICE_EXPORT
        )
        self.message_label = QLabel(self)
        self.message_label.setWordWrap(True)
        self.message_label.setVisible(False)
        self._message = PageMessage(self.message_label, self._vm, self._catalog)
        self.filters = InvoiceFilterPanel(
            self._vm,
            self._catalog,
            trailing=(self.export_button, self.message_label),
            before_change=self._message.dismiss,
            parent=self,
        )
        self.status_label = QLabel(self)
        self.status_label.setProperty("role", "muted")
        self.totals_label = QLabel(self)
        self.totals_label.setWordWrap(True)
        self.prev_button = named(ActionButton(variant=Variant.GHOST, parent=self), INVOICE_PREV)
        self.next_button = named(ActionButton(variant=Variant.GHOST, parent=self), INVOICE_NEXT)
        self.page_label = QLabel(self)
        self.count_label = QLabel(self)
        self.detail_area = InvoiceDetailArea(self._vm, self._catalog, self._passage, self)
        self.detail = self.detail_area.xml
        self.record = self.detail_area.record
        self.pane = self.detail_area.pane
        self._menu = InvoiceMenu(self._catalog, self)
        self._vertical = QSplitter(Qt.Orientation.Vertical, self)

    def _build_layout(self) -> None:
        paging = paging_row(self.prev_button, self.page_label, self.next_button, self.count_label)
        card = list_card(self, self.table, self.status_label, self.totals_label, paging)
        splitter = self._vertical
        splitter.addWidget(card)
        splitter.addWidget(self.detail_area)
        splitter.setStretchFactor(0, LIST_STRETCH)
        splitter.setStretchFactor(1, DETAIL_STRETCH)
        column = QVBoxLayout(self)
        column.addWidget(filter_card(self, self.filters))
        column.addWidget(self._with_pane(splitter), 1)
        chain_focus(
            [
                *self.filters.focus_chain(),
                self.export_button,
                self.table,
                self.prev_button,
                self.next_button,
                *self.detail_area.focus_chain(),
            ]
        )

    def _with_pane(self, left: QWidget) -> QWidget:
        """The list and the detail, and the page pane beside them when there is one."""
        if self.pane is None:
            return left
        row = beside_pane(left, self.pane, self)
        self._columns = row
        return row

    def _wire(self) -> None:
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        self.table.escape_pressed.connect(self._clear_selection)
        self.table.context_requested.connect(self._show_menu)
        self.table.doubleClicked.connect(self._on_double_clicked)
        self.export_button.clicked.connect(self._on_export)
        self.prev_button.clicked.connect(lambda _checked=False: self._act(self._vm.previous_page))
        self.next_button.clicked.connect(lambda _checked=False: self._act(self._vm.next_page))
        self._menu.pdf.triggered.connect(lambda _checked=False: self._vm.open_pdf())
        self._menu.xml.triggered.connect(lambda _checked=False: self._vm.open_xml())
        self._menu.folder.triggered.connect(lambda _checked=False: self._vm.show_in_folder())
        self.record.answer_sent.connect(self._message.forget)
        self.record.correction_opened.connect(self._keep_selection_whole)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the texts of the page's own widgets and of the detail; then redraw."""
        catalog = self._catalog
        self.export_button.setText(catalog.t("invoices.export"))
        self.export_button.setToolTip(catalog.t("invoices.export_tip"))
        self.export_button.setAccessibleName(catalog.t("invoices.a11y_export"))
        self.prev_button.setText(catalog.t("invoices.previous"))
        self.next_button.setText(catalog.t("invoices.next"))
        self.table.setAccessibleName(catalog.t("invoices.a11y_list"))
        self._model.refresh_texts()
        self._menu.apply_texts()
        self.detail_area.apply_texts()
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Draw the view model's state. Showing it runs nothing and fires no selection signal."""
        self._redrawing = True
        try:
            self._draw_list()
            self._draw_paging()
            self._draw_status()
            self._message.draw()
            self._draw_selection()
        finally:
            self._redrawing = False
        self.detail_area.redraw()
        self._show_pane(self.detail_area.shows_record)

    def _draw_list(self) -> None:
        bar = self.table.verticalScrollBar()
        position = bar.value()
        current = self._vm.current
        self._model.set_rows(current.rows)
        bar.setValue(position)
        self.table.setVisible(bool(current.rows))
        text = totals_text(self._catalog, current.totals, current.without_currency)
        self.totals_label.setText(text)
        self.totals_label.setVisible(bool(text))

    def _draw_paging(self) -> None:
        current = self._vm.current
        self.prev_button.setEnabled(current.page > 0 and not current.loading)
        self.next_button.setEnabled(current.page + 1 < current.page_count and not current.loading)
        self.page_label.setText(
            self._catalog.t("invoices.page", page=current.page + 1, page_count=current.page_count)
        )
        self.count_label.setText(self._catalog.t("invoices.count", total=f"{current.total:,}"))

    def _draw_status(self) -> None:
        current = self._vm.current
        if current.loading:
            text = self._catalog.t("invoices.loading")
        elif not current.rows:
            text = self._catalog.t("invoices.empty")
        else:
            text = ""
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    def _draw_selection(self) -> None:
        selected = self._vm.selected_ref
        if selected is None:
            self.table.clearSelection()
            return
        for position, row in enumerate(self._vm.current.rows):
            if parse_ref(row.row_ref) == selected:
                self.table.selectRow(position)
                return

    def _show_pane(self, shown: bool) -> None:
        """Show or hide the page pane of a record. The first record gives the columns the 3 : 2
        split and the detail its height; the totals wait while the pane shows."""
        if self.pane is None:
            return
        self.table.fit_beside_pane(shown)
        if shown and not self._record_split_set:
            self._record_split_set = True
            self._vertical.setSizes(record_split(self._vertical.height()))
        if shown and not self._split_set and self._columns is not None:
            self._split_set = True
            self._columns.setSizes(default_split(self.width()))
        self.pane.setVisible(shown)
        self.totals_label.setVisible(not shown and bool(self.totals_label.text()))
        self._keep_selection_whole()

    def _keep_selection_whole(self) -> None:
        """Scroll the list so the selected row lies whole in its visible part."""
        rows = self.table.selectionModel().selectedRows()
        if rows:
            self.table.scrollTo(rows[0], QAbstractItemView.ScrollHint.EnsureVisible)

    # --- user input ------------------------------------------------------------------------
    def _act(self, action: Callable[[], None]) -> None:
        """A user action clears the message on screen, then runs."""
        self._message.dismiss()
        action()

    def _on_selection_changed(self, *_args: object) -> None:
        if self._redrawing:
            return
        indexes: list[QModelIndex] = self.table.selectionModel().selectedRows()
        if not indexes:
            self._act(lambda: self._vm.select(None))
            return
        ref = parse_ref(self._model.row_at(indexes[0].row()).row_ref)
        self._act(lambda: self._vm.select(ref))

    def _clear_selection(self) -> None:
        self.table.clearSelection()

    def _on_double_clicked(self, index: QModelIndex) -> None:
        """Open the PDF only when the row is the invoice loaded now, not one still being read."""
        row = self._model.row_at(index.row())
        loaded = self._vm.selected
        if loaded is not None and row.row_ref == loaded.ref:
            self._act(self._vm.open_pdf)

    def _show_menu(self, position: QPoint) -> None:
        selected = self._vm.selected
        self._menu.show_at(
            position,
            has_selection=selected is not None,
            can_open_pdf=selected is not None and selected.can_open_pdf,
            is_xml=isinstance(selected, InvoiceDetailView),
        )

    def _on_export(self) -> None:
        """Ask for a file; the dialog asked about overwriting, so an existing file is replaced."""
        target = self._choose(self)
        if target is None:
            self._act(lambda: None)
            return
        # Forget the old message: the export result is shown whatever it says.
        self._message.forget()
        self._vm.export(target, overwrite=target.exists())

    # --- teardown --------------------------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """The first time the tab is shown, read the list; later shows read nothing."""
        super().showEvent(event)
        if not self._loaded:
            self._loaded = True
            self._vm.refresh()

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog; the main window is closing."""
        self._unsubscribe()
        self._unsubscribe_texts()
        self.filters.dispose()
        self.detail_area.dispose()
