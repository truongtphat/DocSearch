"""The Contracts screen (M15-T23): the filters, the list, the totals, the paging, the export and the
chosen contract in full, drawn from :class:`ContractsViewModel`.

Top to bottom: the filter row (its folded panel below it, the Export button beside it), then a
vertical splitter with the list card (table, status line, totals, paging) above the detail pane.
Views hold no rule: the view model decides what is shown, what a filter means and what an export
writes. The page reads the index only the first time it is shown. Every visible text comes from the
catalog and is set again on a language change; the selection and the scroll positions survive a
redraw, and so does the typed text of the filters.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QFileDialog, QLabel, QSplitter, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import CONTRACT_EXPORT, CONTRACT_NEXT, CONTRACT_PREV, named
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.contract_detail import ContractDetailPane
from docsearch.gui.views.contract_filter_panel import ContractFilterPanel
from docsearch.gui.views.contract_table import (
    ContractListModel,
    ContractTableView,
    totals_text,
)
from docsearch.gui.views.invoice_layout import chain_focus, filter_card, list_card, paging_row
from docsearch.gui.views.passage_pane import PassagePane
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.polish import set_properties

LIST_STRETCH: Final = 1  # the list and the detail take the same height (about half each)
DETAIL_STRETCH: Final = 1
PAGE_STRETCH: Final = 2  # the list and the detail take 3 parts of the width, the page 2
LIST_WIDTH_STRETCH: Final = 3
ChooseFile = Callable[[QWidget], Path | None]


def default_split(total: int) -> list[int]:
    """The widths of the list (left) and the page pane (right): 3 parts to 2 of ``total``."""
    left = total * LIST_WIDTH_STRETCH // (LIST_WIDTH_STRETCH + PAGE_STRETCH)
    return [left, total - left]


def ask_export_target(parent: QWidget, catalog: Catalog) -> Path | None:
    """The save dialog of the export (``*.xlsx``); None when the user cancels."""
    name, _selected_filter = QFileDialog.getSaveFileName(
        parent,
        catalog.t("contracts.export_title"),
        catalog.t("contracts.export_name"),
        catalog.t("contracts.export_filter"),
    )
    return Path(name) if name else None


class ContractsPage(QWidget):
    """The Contracts screen: filters, list, totals, paging, the chosen contract and export."""

    def __init__(
        self,
        vm: ContractsViewModel,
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
        self._build_widgets()
        self._build_layout()
        self._wire()
        self._unsubscribe = vm.subscribe(self.redraw)
        self._unsubscribe_texts = catalog.subscribe(self.apply_texts)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_widgets(self) -> None:
        self._model = ContractListModel(self._catalog, self)
        self.table = ContractTableView(self._model, self)
        self.export_button = named(
            ActionButton(variant=Variant.SECONDARY, parent=self), CONTRACT_EXPORT
        )
        self.message_label = QLabel(self)
        self.message_label.setWordWrap(True)
        self.message_label.setVisible(False)
        self.filters = ContractFilterPanel(
            self._vm,
            self._catalog,
            trailing=(self.export_button, self.message_label),
            parent=self,
        )
        self.status_label = QLabel(self)
        set_properties(self.status_label, {"role": "muted"})
        self.totals_label = QLabel(self)
        self.totals_label.setWordWrap(True)
        self.prev_button = named(ActionButton(variant=Variant.GHOST, parent=self), CONTRACT_PREV)
        self.next_button = named(ActionButton(variant=Variant.GHOST, parent=self), CONTRACT_NEXT)
        self.page_label = QLabel(self)
        self.count_label = QLabel(self)
        self.detail = ContractDetailPane(self._vm, self._catalog, self)
        self.pane = None
        if self._passage is not None:
            self.pane = PassagePane(self._passage, self._catalog, self._vm.passage_of, self)

    def _build_layout(self) -> None:
        paging = paging_row(self.prev_button, self.page_label, self.next_button, self.count_label)
        card = list_card(self, self.table, self.status_label, self.totals_label, paging)
        splitter = QSplitter(Qt.Orientation.Vertical, self)
        splitter.addWidget(card)
        splitter.addWidget(self.detail)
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
                *self.detail.focus_chain(),
                *(() if self.pane is None else self.pane.focus_chain()),
            ]
        )

    def _with_pane(self, left: QWidget) -> QWidget:
        """The list and the detail, and the page pane beside them when there is one (M15-T26)."""
        if self.pane is None:
            return left
        row = QSplitter(Qt.Orientation.Horizontal, self)
        row.addWidget(left)
        row.addWidget(self.pane)
        row.setStretchFactor(0, LIST_WIDTH_STRETCH)
        row.setStretchFactor(1, PAGE_STRETCH)
        row.setCollapsible(0, False)
        row.setCollapsible(1, False)
        self._columns = row
        return row

    def _wire(self) -> None:
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        self.table.escape_pressed.connect(self.table.clearSelection)
        self.export_button.clicked.connect(self._on_export)
        if self.pane is not None:
            self.detail.field_chosen.connect(self.pane.choose)
        self.prev_button.clicked.connect(lambda _checked=False: self._vm.previous_page())
        self.next_button.clicked.connect(lambda _checked=False: self._vm.next_page())

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the texts of the page's own widgets and of the detail pane; then redraw."""
        catalog = self._catalog
        self.export_button.setText(catalog.t("contracts.export"))
        self.export_button.setToolTip(catalog.t("contracts.export_tip"))
        self.export_button.setAccessibleName(catalog.t("contracts.a11y_export"))
        self.prev_button.setText(catalog.t("contracts.previous"))
        self.next_button.setText(catalog.t("contracts.next"))
        self.table.setAccessibleName(catalog.t("contracts.a11y_list"))
        self._model.refresh_texts()
        self.detail.apply_texts()
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Draw the view model's state. Showing it runs nothing and fires no selection signal."""
        self._redrawing = True
        try:
            self._draw_list()
            self._draw_paging()
            self._draw_status()
            self._draw_message()
            self._draw_selection()
        finally:
            self._redrawing = False
        self.detail.redraw()
        if self.pane is not None:
            self._show_pane(self._vm.selected is not None)

    def _draw_list(self) -> None:
        bar = self.table.verticalScrollBar()
        position = bar.value()
        self._model.set_rows(self._vm.current.rows)
        bar.setValue(position)
        self.table.setVisible(bool(self._vm.current.rows))
        self.totals_label.setText(totals_text(self._catalog, self._vm.current.totals))
        self.totals_label.setVisible(bool(self._vm.current.totals))

    def _draw_paging(self) -> None:
        current = self._vm.current
        self.prev_button.setEnabled(current.page > 0 and not current.loading)
        self.next_button.setEnabled(current.page + 1 < current.page_count and not current.loading)
        self.page_label.setText(
            self._catalog.t("contracts.page", page=current.page + 1, page_count=current.page_count)
        )
        self.count_label.setText(self._catalog.t("contracts.count", total=f"{current.total:,}"))

    def _draw_status(self) -> None:
        current = self._vm.current
        if current.loading:
            text = self._catalog.t("contracts.loading")
        elif not current.rows:
            text = self._catalog.t("contracts.empty")
        else:
            text = ""
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    def _draw_message(self) -> None:
        """A list error or a success notice; a refused answer is shown at its field instead."""
        error = self._vm.error
        notice = self._vm.notice
        if error is not None:
            set_properties(self.message_label, {"role": "error"})
            self.message_label.setText(self._catalog.t(error))
        elif notice is not None:
            set_properties(self.message_label, {"role": "notice"})
            self.message_label.setText(self._catalog.t(notice, count=self._vm.notice_count))
        self.message_label.setVisible(error is not None or notice is not None)

    def _draw_selection(self) -> None:
        selected = self._vm.selected_id
        if selected is None:
            self.table.clearSelection()
            return
        for position, row in enumerate(self._vm.current.rows):
            if row.id == selected:
                self.table.selectRow(position)
                return

    # --- user input ------------------------------------------------------------------------
    def _on_selection_changed(self, *_args: object) -> None:
        if self._redrawing:
            return
        indexes: list[QModelIndex] = self.table.selectionModel().selectedRows()
        if not indexes:
            self._vm.select(None)
            return
        self._vm.select(self._model.row_at(indexes[0].row()).id)

    def _show_pane(self, shown: bool) -> None:
        """Show or hide the page pane; the first time it shows, the columns take the 3 : 2 split."""
        if self.pane is None:
            return
        self.table.fit_beside_pane(shown)
        first = shown and not self._split_set
        if first and self._columns is not None:
            self._split_set = True
            self._columns.setSizes(default_split(self.width()))
        self.pane.setVisible(shown)

    def _on_export(self) -> None:
        """Ask for a file; the dialog asked about overwriting, so an existing file is replaced."""
        target = self._choose(self)
        if target is None:
            return
        self._vm.export(target, overwrite=target.exists())

    # --- first show and teardown -----------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """The first time the screen is shown, read the list; later shows read nothing."""
        super().showEvent(event)
        if not self._loaded:
            self._loaded = True
            self._vm.refresh()

    def dispose(self) -> None:
        """Stop listening to the view model and the catalog; the main window is closing."""
        self._unsubscribe()
        self._unsubscribe_texts()
        self.filters.dispose()
        if self.pane is not None:
            self.pane.dispose()
