"""The filter row and the folded panel of the Contracts screen (M15-T23).

The row (always visible) has party, tax code, "Only contracts to check", the Export button (given by
the page) and the "More filters" toggle. The folded panel has the value range, the signing and end
dates (from / to), the currency, the sort order and Reset. A change builds the new state from the
view model's filters (``dataclasses.replace``) and hands it to ``set_filters``. Text fields apply on
Enter or after the debounce (``filter_fields``), never per key. A refused value shows its catalog
message under the panel; the typed text stays in its field. No rule lives here.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, Final

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.document_lists import ListSort
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    CONTRACT_FILTER_PARTY,
    CONTRACT_FILTER_TAX_CODE,
    CONTRACT_MORE_FILTERS,
    CONTRACT_NEEDS_CHECKING,
    CONTRACT_RESET,
    named,
)
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.advanced_rows import (
    SORT_CHARS,
    add_all,
    combo_box,
    muted_label,
    signals_blocked,
)
from docsearch.gui.views.filter_fields import FilterFields
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.polish import set_properties

SORT_ORDER: Final = tuple(ListSort)
SORT_KEYS: Final[dict[ListSort, str]] = {
    ListSort.DATE_DESC: "contracts.sort_date_desc",
    ListSort.DATE_ASC: "contracts.sort_date_asc",
    ListSort.VALUE_DESC: "contracts.sort_value_desc",
    ListSort.VALUE_ASC: "contracts.sort_value_asc",
    ListSort.END_ASC: "contracts.sort_end_asc",
}
# Text fields with their label keys: the row, then the two lines of the folded panel.
ROW_FIELDS: Final = (
    ("party", "contracts.label_party", CONTRACT_FILTER_PARTY),
    ("tax_code", "contracts.label_tax_code", CONTRACT_FILTER_TAX_CODE),
)
PANEL_FIRST: Final = (
    ("value_min", "contracts.label_value_min"),
    ("value_max", "contracts.label_value_max"),
    ("date_from", "contracts.label_date_from"),
    ("date_to", "contracts.label_date_to"),
    ("end_from", "contracts.label_end_from"),
    ("end_to", "contracts.label_end_to"),
)
CURRENCY_FIELD: Final = ("currency", "contracts.label_currency")


class ContractFilterPanel(QWidget):
    """The filter row, the folded panel below it, and the message line of a refused filter."""

    def __init__(
        self,
        vm: ContractsViewModel,
        catalog: Catalog,
        *,
        trailing: Sequence[QWidget] = (),
        before_change: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._before_change = before_change
        self._fields = FilterFields(self, self._apply_texts)
        self._edits: dict[str, QLineEdit] = self._fields.edits
        self._texts: list[tuple[QLabel, str]] = []
        self._focus: list[QWidget] = []
        self._build_row()
        self._build_panel()
        self._build_layout(trailing)
        self._unsubscribe_vm = vm.subscribe(self.redraw)
        self._unsubscribe_texts = catalog.subscribe(self.apply_texts)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _label(self, key: str) -> QLabel:
        label = muted_label(self)
        self._texts.append((label, key))
        return label

    def _field(self, name: str, key: str) -> tuple[QLabel, QLineEdit]:
        """A label and a line edit for filter ``name``; the edit applies on Enter or later."""
        label = self._label(key)
        edit = self._fields.edit(name)
        self._focus.append(edit)
        return label, edit

    def _build_row(self) -> None:
        self._row: list[QWidget] = []
        for name, key, object_name in ROW_FIELDS:
            label, edit = self._field(name, key)
            named(edit, object_name)
            self._row.extend((label, edit))
        self._checking = named(QCheckBox(self), CONTRACT_NEEDS_CHECKING)
        self._checking.toggled.connect(lambda checked: self._changed(needs_checking=checked))
        self._more = named(QPushButton(self), CONTRACT_MORE_FILTERS)
        set_properties(self._more, {"role": "chip"})
        self._more.setCheckable(True)
        self._more.toggled.connect(self._on_more_toggled)
        self._row.extend((self._checking, self._more))
        self._focus.extend((self._checking, self._more))

    def _build_panel(self) -> None:
        self._panel = QWidget(self)
        self._first: list[QWidget] = []
        for name, key in PANEL_FIRST:
            label, edit = self._field(name, key)
            self._first.extend((label, edit))
        self._currency_label, self._currency = self._field(*CURRENCY_FIELD)
        self._sort_label = self._label("contracts.label_sort")
        self._sort = combo_box(self._panel, len(SORT_ORDER), SORT_CHARS)
        self._sort.currentIndexChanged.connect(lambda index: self._changed(sort=SORT_ORDER[index]))
        self._reset = named(ActionButton(variant=Variant.GHOST, parent=self._panel), CONTRACT_RESET)
        self._reset.clicked.connect(self._on_reset)
        self._focus.extend((self._sort, self._reset))
        self._error = QLabel(self)
        self._error.setProperty("role", "error")
        self._error.setWordWrap(True)
        self._error.setVisible(False)

    def _build_layout(self, trailing: Sequence[QWidget]) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        add_all(row, self._row)
        row.addStretch(1)
        add_all(row, trailing)
        column.addLayout(row)
        panel = QVBoxLayout(self._panel)
        panel.setContentsMargins(0, 0, 0, 0)
        first = QHBoxLayout()
        add_all(first, self._first)
        first.addStretch(1)
        second = QHBoxLayout()
        add_all(
            second,
            (
                self._currency_label,
                self._currency,
                self._sort_label,
                self._sort,
                self._reset,
            ),
        )
        second.addStretch(1)
        panel.addLayout(first)
        panel.addLayout(second)
        self._panel.setVisible(False)
        column.addWidget(self._panel)
        column.addWidget(self._error)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every label, the toggle, Reset, the check box and the sort items; then redraw."""
        catalog = self._catalog
        for label, key in self._texts:
            label.setText(catalog.t(key))
        self._checking.setText(catalog.t("contracts.label_needs_checking"))
        self._reset.setText(catalog.t("contracts.reset"))
        self._fill_sort()
        self.redraw()

    def _fill_sort(self) -> None:
        with signals_blocked(self._sort):
            index = self._sort.currentIndex()
            for position, sort in enumerate(SORT_ORDER):
                self._sort.setItemText(position, self._catalog.t(SORT_KEYS[sort]))
            self._sort.setCurrentIndex(index)

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the view model's filters. A field being typed in, or waiting for its debounce,
        keeps its text; the check box and the sort list are set without firing their signals."""
        state = self._vm.filters
        for name in self._edits:
            self._fields.show(name, str(getattr(state, name)))
        with signals_blocked(self._checking, self._sort):
            self._checking.setChecked(state.needs_checking)
            self._sort.setCurrentIndex(SORT_ORDER.index(state.sort))
        self._more.setText(self._more_text())
        self._show_error()

    def _more_text(self) -> str:
        key = "contracts.fewer_filters" if self._more.isChecked() else "contracts.more_filters"
        return self._catalog.t(key)

    def _show_error(self) -> None:
        key = self._vm.filter_error
        self._error.setText("" if key is None else self._catalog.t(key))
        self._error.setVisible(key is not None)

    # --- user input ------------------------------------------------------------------------
    def _on_more_toggled(self, checked: bool) -> None:
        self._panel.setVisible(checked)
        self._more.setText(self._more_text())

    def _apply_texts(self, texts: dict[str, str]) -> None:
        """Every text field as typed goes to the view model; the other fields are kept."""
        self._changed(**texts)

    def _changed(self, **fields: Any) -> None:
        if self._before_change is not None:
            self._before_change()
        self._vm.set_filters(replace(self._vm.filters, **fields))

    def _on_reset(self) -> None:
        self._fields.drop_pending()
        if self._before_change is not None:
            self._before_change()
        self._vm.reset_filters()

    # --- focus and teardown ----------------------------------------------------------------
    def focus_chain(self) -> list[QWidget]:
        """The filter widgets in keyboard order: the row first, then the folded panel."""
        return list(self._focus)

    def dispose(self) -> None:
        """Stop the debounce timer and stop listening to the view model and the catalog."""
        self._fields.stop()
        self._unsubscribe_vm()
        self._unsubscribe_texts()
