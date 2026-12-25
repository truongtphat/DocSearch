"""The filter row and the folded panel of the Invoices tab (M13-T11).

The row (always visible) has seller, buyer and tax code, "only invoices with problems", and the
"More filters" toggle. The folded panel has the totals, the issue dates, the quick period, the
currency, the sort order and Reset. A change builds the new state from the view model's filters
(``dataclasses.replace``) and hands it to ``set_filters``. Text edits apply on Enter or after
``DEBOUNCE_MS`` without typing (see ``filter_fields``), never per key. A refused value shows its
catalog message under the panel; the typed text stays in its field.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, Final

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceSource
from docsearch.domain.search_spec import Period
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_MORE_FILTERS,
    INVOICE_NEEDS_CHECKING,
    INVOICE_PROBLEMS_ONLY,
    INVOICE_RESET,
    named,
)
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.advanced_rows import (
    PERIOD_CHARS,
    PERIOD_ORDER,
    SORT_CHARS,
    add_all,
    combo_box,
    muted_label,
    period_key,
    signals_blocked,
)
from docsearch.gui.views.filter_fields import DEBOUNCE_MS, FilterFields
from docsearch.gui.views.invoice_source_boxes import SourceBoxes
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.flow_layout import FlowLayout
from docsearch.gui.widgets.polish import set_properties

__all__ = ["DEBOUNCE_MS", "InvoiceFilterPanel"]

ANY_PERIOD_KEY: Final = "advanced.period_any"
SORT_ORDER: Final = tuple(InvoiceSort)
SORT_KEYS: Final = {
    InvoiceSort.DATE_DESC: "invoices.sort_date_desc",
    InvoiceSort.DATE_ASC: "invoices.sort_date_asc",
    InvoiceSort.TOTAL_DESC: "invoices.sort_total_desc",
    InvoiceSort.TOTAL_ASC: "invoices.sort_total_asc",
    InvoiceSort.SELLER_ASC: "invoices.sort_seller",
}
# Text fields with their label keys: the row, then the two lines of the folded panel.
ROW_FIELDS: Final = (
    ("seller", "invoices.label_seller"),
    ("buyer", "invoices.label_buyer"),
    ("tax_code", "invoices.label_tax_code"),
)
PANEL_FIRST: Final = (
    ("total_min", "invoices.label_total_min"),
    ("total_max", "invoices.label_total_max"),
    ("date_from", "invoices.label_date_from"),
    ("date_to", "invoices.label_date_to"),
)
CURRENCY_FIELD: Final = ("currency", "invoices.label_currency")


def _period_index(period: Period | None) -> int:
    """Combo position of a quick period; position 0 is "any time" (no period)."""
    return 0 if period is None else PERIOD_ORDER.index(period) + 1


def _period_of(index: int) -> Period | None:
    return None if index == 0 else PERIOD_ORDER[index - 1]


class InvoiceFilterPanel(QWidget):
    """The filter row, the folded panel below it, and the message line of a refused filter."""

    def __init__(
        self,
        vm: InvoicesViewModel,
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

    def _pair(self, name: str, key: str) -> QWidget:
        """A label and its line edit as one item of the row, so that a wrap never splits them."""
        label, edit = self._field(name, key)
        pair = QWidget(self)
        line = QHBoxLayout(pair)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(label)
        line.addWidget(edit)
        return pair

    def _field(self, name: str, key: str) -> tuple[QLabel, QLineEdit]:
        """A label and a line edit for state field ``name``; the edit applies on Enter or later."""
        label = self._label(key)
        edit = self._fields.edit(name)
        self._focus.append(edit)
        return label, edit

    def _build_row(self) -> None:
        self._row: list[QWidget] = []
        for name, key in ROW_FIELDS:
            self._row.append(self._pair(name, key))
        self._flagged = named(QCheckBox(self), INVOICE_PROBLEMS_ONLY)
        self._flagged.toggled.connect(lambda checked: self._changed(flagged_only=checked))
        self._to_check = named(QCheckBox(self), INVOICE_NEEDS_CHECKING)
        self._to_check.toggled.connect(lambda checked: self._changed(needs_checking=checked))
        self._more = named(QPushButton(self), INVOICE_MORE_FILTERS)
        set_properties(self._more, {"role": "chip"})
        self._more.setCheckable(True)
        self._more.toggled.connect(self._on_more_toggled)
        self._row.extend((self._flagged, self._to_check, self._more))
        self._focus.extend((self._flagged, self._to_check, self._more))

    def _build_panel(self) -> None:
        self._panel = QWidget(self)
        self._first: list[QWidget] = []
        for name, key in PANEL_FIRST:
            self._first.extend(self._field(name, key))
        self._sources = SourceBoxes(self._catalog, self._on_source_toggled, self._panel)
        self._focus.extend(self._sources.focus_chain())
        self._period_label = self._label("invoices.label_period")
        self._period = combo_box(self._panel, len(PERIOD_ORDER) + 1, PERIOD_CHARS)
        self._period.currentIndexChanged.connect(
            lambda index: self._changed(period=_period_of(index))
        )
        self._focus.append(self._period)
        self._currency_label, self._currency = self._field(*CURRENCY_FIELD)
        self._sort_label = self._label("invoices.label_sort")
        self._sort = combo_box(self._panel, len(SORT_ORDER), SORT_CHARS)
        self._sort.currentIndexChanged.connect(lambda index: self._changed(sort=SORT_ORDER[index]))
        self._reset = named(ActionButton(variant=Variant.GHOST, parent=self._panel), INVOICE_RESET)
        self._reset.clicked.connect(self._on_reset)
        self._focus.extend((self._sort, self._reset))
        self._error = QLabel(self)
        self._error.setProperty("role", "error")
        self._error.setWordWrap(True)
        self._error.setVisible(False)

    def _build_layout(self, trailing: Sequence[QWidget]) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        row = FlowLayout()
        for widget in self._row:
            row.addWidget(widget)
        for widget in trailing:
            row.addWidget(widget, trailing=True)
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
                self._period_label,
                self._period,
                self._currency_label,
                self._currency,
                self._sort_label,
                self._sort,
                self._reset,
            ),
        )
        second.addStretch(1)
        panel.addLayout(first)
        panel.addWidget(self._sources)
        panel.addLayout(second)
        self._panel.setVisible(False)
        column.addWidget(self._panel)
        column.addWidget(self._error)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every label, the toggle, Reset, the flag box and the combo items; then redraw."""
        catalog = self._catalog
        for label, key in self._texts:
            label.setText(catalog.t(key))
        self._flagged.setText(catalog.t("invoices.label_flagged"))
        self._to_check.setText(catalog.t("invoices.label_needs_checking"))
        self._sources.apply_texts()
        self._reset.setText(catalog.t("invoices.reset"))
        self._fill_combo(self._period, [ANY_PERIOD_KEY, *(period_key(p) for p in PERIOD_ORDER)])
        self._fill_combo(self._sort, [SORT_KEYS[sort] for sort in SORT_ORDER])
        self.redraw()

    def _fill_combo(self, box: QComboBox, keys: Sequence[str]) -> None:
        with signals_blocked(box):
            index = box.currentIndex()
            for position, key in enumerate(keys):
                box.setItemText(position, self._catalog.t(key))
            box.setCurrentIndex(index)

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the view model's filters. A field being typed in, or waiting for its debounce,
        keeps its text; combos and the flag box are set without firing their signals."""
        state = self._vm.filters
        for name in self._edits:
            self._fields.show(name, str(getattr(state, name)))
        with signals_blocked(self._flagged, self._to_check, self._period, self._sort):
            self._flagged.setChecked(state.flagged_only)
            self._to_check.setChecked(state.needs_checking)
            self._period.setCurrentIndex(_period_index(state.period))
            self._sort.setCurrentIndex(SORT_ORDER.index(state.sort))
        self._sources.redraw(state.sources)
        self._more.setText(self._more_text())
        self._show_error()

    def _more_text(self) -> str:
        key = "invoices.fewer_filters" if self._more.isChecked() else "invoices.more_filters"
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

    def _on_source_toggled(self, source: InvoiceSource, ticked: bool) -> None:
        """A source box was ticked or unticked: the listed sources change by that one source."""
        current = self._vm.filters.sources
        listed = current | {source} if ticked else current - {source}
        self._changed(sources=frozenset(listed))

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
