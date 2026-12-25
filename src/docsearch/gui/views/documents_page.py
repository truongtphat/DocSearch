"""The Invoices tab of the main window (M15-T23): a switch Invoices or Contracts above the lists.

With the contracts view model the tab shows two radio choices at its top, Invoices first; the chosen
one's page is in a stack below. Without it the tab is the Invoices page alone, as before. The tab
keeps its name and its place in the top bar. Each page reads the index only the first time it is
shown (the pages do that themselves). Closing the tab stops both pages.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QRadioButton,
    QStackedWidget,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    DOCUMENT_SWITCH,
    DOCUMENT_SWITCH_CONTRACTS,
    DOCUMENT_SWITCH_INVOICES,
    named,
)
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.contracts_page import ChooseFile, ContractsPage
from docsearch.gui.views.invoices_page import InvoicesPage

SHOW_INVOICES: Final = "invoices"
SHOW_CONTRACTS: Final = "contracts"
_SWITCH_CHOICES: Final = (
    (SHOW_INVOICES, DOCUMENT_SWITCH_INVOICES),
    (SHOW_CONTRACTS, DOCUMENT_SWITCH_CONTRACTS),
)


ARROW_KEYS: Final = frozenset({Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down})


def _page_margins(widget: QWidget) -> tuple[int, int]:
    """The left and top margins of a default layout: the pages below the switch use the same."""
    style = widget.style()
    return (
        style.pixelMetric(QStyle.PixelMetric.PM_LayoutLeftMargin),
        style.pixelMetric(QStyle.PixelMetric.PM_LayoutTopMargin),
    )


class SwitchChoice(QRadioButton):
    """A choice of the switch; an arrow key is reported so the other choice is taken."""

    arrow_pressed = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """An arrow key asks for the other choice; every other key is the radio button's own."""
        if event.key() in ARROW_KEYS:
            self.arrow_pressed.emit()
            return
        super().keyPressEvent(event)


class DocumentsPage(QWidget):
    """The switch and the stack of the Invoices and the Contracts pages."""

    def __init__(
        self,
        invoices: InvoicesViewModel,
        catalog: Catalog,
        *,
        contracts: ContractsViewModel | None = None,
        passage: PassageViewModel | None = None,
        invoice_passage: PassageViewModel | None = None,
        choose_file: ChooseFile | None = None,
        choose_contract_file: ChooseFile | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._switch: QWidget | None = None
        self._choices: dict[str, QRadioButton] = {}
        self._pages: dict[str, QWidget] = {}
        self._stack = QStackedWidget(self)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        if contracts is not None:
            self._build_switch(column)
        # The invoices have their own page view model: the page of the Contracts is not theirs.
        self.invoices = InvoicesPage(
            invoices, catalog, choose_file=choose_file, passage=invoice_passage, parent=self
        )
        self._pages[SHOW_INVOICES] = self.invoices
        self._stack.addWidget(self.invoices)
        self.contracts: ContractsPage | None = None
        if contracts is not None:
            self.contracts = ContractsPage(
                contracts,
                catalog,
                choose_file=choose_contract_file,
                passage=passage,
                parent=self,
            )
            self._pages[SHOW_CONTRACTS] = self.contracts
            self._stack.addWidget(self.contracts)
        column.addWidget(self._stack, 1)
        self._unsubscribe_texts = catalog.subscribe(self.apply_texts)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_switch(self, column: QVBoxLayout) -> None:
        """Two exclusive radio choices in a row, Invoices first; arrow keys move between them."""
        self._switch = named(QWidget(self), DOCUMENT_SWITCH)
        row = QHBoxLayout(self._switch)
        left, top = _page_margins(self)
        row.setContentsMargins(left, top, left, 0)
        group = QButtonGroup(self._switch)
        group.setExclusive(True)
        for name, object_name in _SWITCH_CHOICES:
            button = named(SwitchChoice(self._switch), object_name)
            group.addButton(button)
            row.addWidget(button)
            self._choices[name] = button
            button.toggled.connect(lambda checked, name=name: self._on_toggled(name, checked))
            button.arrow_pressed.connect(lambda name=name: self._take_other(name))
        row.addStretch(1)
        self._choices[SHOW_INVOICES].setChecked(True)
        column.addWidget(self._switch)

    def _take_other(self, name: str) -> None:
        """An arrow key on choice ``name`` takes the other choice and gives it the focus."""
        other = SHOW_CONTRACTS if name == SHOW_INVOICES else SHOW_INVOICES
        self._choices[other].setChecked(True)
        self._choices[other].setFocus()

    def _on_toggled(self, name: str, checked: bool) -> None:
        """The chosen radio shows its page; a choice whose page is not built yet does nothing."""
        page = self._pages.get(name)
        if checked and page is not None:
            self._stack.setCurrentWidget(page)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """The two choices and the switch's accessible name, in the catalog's language."""
        if self._switch is None:
            return
        self._switch.setAccessibleName(self._catalog.t("documents.a11y_switch"))
        for name, button in self._choices.items():
            button.setText(self._catalog.t(f"documents.{name}"))
            button.setAccessibleName(button.text())

    # --- what is shown ---------------------------------------------------------------------
    def shown_list(self) -> str:
        """Which list the tab shows now: ``invoices`` or ``contracts``."""
        current = self._stack.currentWidget()
        return next(name for name, page in self._pages.items() if page is current)

    def show_list(self, name: str) -> None:
        """Show the Invoices or the Contracts list; the switch follows it."""
        if name not in self._pages:
            return
        if name in self._choices:
            self._choices[name].setChecked(True)
        self._stack.setCurrentWidget(self._pages[name])

    # --- teardown --------------------------------------------------------------------------
    def dispose(self) -> None:
        """Stop both pages and the catalog; the main window is closing."""
        self.invoices.dispose()
        if self.contracts is not None:
            self.contracts.dispose()
        self._unsubscribe_texts()
