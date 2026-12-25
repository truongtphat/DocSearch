"""The Invoices tab with its switch to the Contracts screen (M15-T23), offscreen.

The switch has two exclusive choices (Invoices first), the arrow keys move between them, each list
reads the index only the first time it is shown, closing the tab stops both, and without the
contracts view model the tab has no switch. Fictional data; the services are fakes.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QRadioButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui import object_names as names
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.contracts_page import ContractsPage
from docsearch.gui.views.documents_page import SHOW_CONTRACTS, SHOW_INVOICES, DocumentsPage
from docsearch.gui.views.invoices_page import InvoicesPage
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers, FakeContractSource, FakeOpener, detail_of
from tests.gui.test_invoices_vm import FakeInvoiceSource, summary

pytestmark = pytest.mark.gui

PAGE = 2


def _page(
    qtbot: QtBot,
    catalog: Catalog | None = None,
    *,
    with_contracts: bool = True,
) -> tuple[DocumentsPage, FakeInvoiceSource, FakeContractSource]:
    text = english_catalog() if catalog is None else catalog
    invoices_source = FakeInvoiceSource((summary(1), summary(2)))
    contracts_source = FakeContractSource((detail_of(1), detail_of(2)))
    invoices = InvoicesViewModel(
        invoices_source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=PAGE
    )
    contracts = (
        ContractsViewModel(
            contracts_source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=PAGE
        )
        if with_contracts
        else None
    )
    page = DocumentsPage(invoices, text, contracts=contracts)
    qtbot.addWidget(page)
    page.show()
    return page, invoices_source, contracts_source


_SWITCH_NAMES = {
    SHOW_INVOICES: names.DOCUMENT_SWITCH_INVOICES,
    SHOW_CONTRACTS: names.DOCUMENT_SWITCH_CONTRACTS,
}


def _radio(page: DocumentsPage, name: str) -> QRadioButton:
    """The radio choice of the switch for ``name`` (``invoices`` or ``contracts``)."""
    radio = page.findChild(QRadioButton, _SWITCH_NAMES[name])
    assert radio is not None
    return radio


def _focus_order(start: QWidget, limit: int = 400) -> list[QWidget]:
    """The widgets in Tab order from ``start`` on, for ``limit`` steps at most."""
    order = [start]
    current = start.nextInFocusChain()
    while current is not start and len(order) < limit:
        order.append(current)
        current = current.nextInFocusChain()
    return order


def test_the_switch_has_two_choices_and_invoices_is_shown_first(qtbot: QtBot) -> None:
    page, _invoices, _contracts = _page(qtbot)
    assert _radio(page, SHOW_INVOICES).text() == "Invoices"
    assert _radio(page, SHOW_CONTRACTS).text() == "Contracts"
    assert _radio(page, SHOW_INVOICES).isChecked() is True
    assert page.shown_list() == SHOW_INVOICES
    assert isinstance(page.invoices, InvoicesPage)


def test_a_choice_shows_its_list_and_the_switch_follows(qtbot: QtBot) -> None:
    page, _invoices, _contracts = _page(qtbot)
    _radio(page, SHOW_CONTRACTS).click()
    assert page.shown_list() == SHOW_CONTRACTS
    assert isinstance(page.contracts, ContractsPage)
    page.show_list(SHOW_INVOICES)
    assert _radio(page, SHOW_INVOICES).isChecked() is True
    assert page.shown_list() == SHOW_INVOICES


def test_the_arrow_keys_move_between_the_two_choices(qtbot: QtBot) -> None:
    page, _invoices, _contracts = _page(qtbot)
    _radio(page, SHOW_INVOICES).setFocus()
    qtbot.keyClick(_radio(page, SHOW_INVOICES), Qt.Key.Key_Right)
    assert _radio(page, SHOW_CONTRACTS).isChecked() is True
    assert page.shown_list() == SHOW_CONTRACTS
    qtbot.keyClick(_radio(page, SHOW_CONTRACTS), Qt.Key.Key_Left)
    assert page.shown_list() == SHOW_INVOICES


def test_without_the_contracts_view_model_there_is_no_switch(qtbot: QtBot) -> None:
    page, _invoices, _contracts = _page(qtbot, with_contracts=False)
    assert page.findChildren(QRadioButton) == []
    assert page.contracts is None
    assert page.shown_list() == SHOW_INVOICES


def test_each_list_reads_the_index_only_the_first_time_it_is_shown(qtbot: QtBot) -> None:
    page, invoices_source, contracts_source = _page(qtbot)
    assert contracts_source.list_queries == []
    assert len(invoices_source.list_queries) == 1
    _radio(page, SHOW_CONTRACTS).click()
    assert len(contracts_source.list_queries) == 1
    _radio(page, SHOW_INVOICES).click()
    _radio(page, SHOW_CONTRACTS).click()
    assert len(contracts_source.list_queries) == 1
    assert len(invoices_source.list_queries) == 1


def test_the_tab_order_goes_from_the_switch_through_the_contracts_list(qtbot: QtBot) -> None:
    page, _invoices, _contracts = _page(qtbot)
    _radio(page, SHOW_CONTRACTS).click()
    order = _focus_order(_radio(page, SHOW_INVOICES))
    positions = {
        name: order.index(widget)
        for name, widget in {
            "party": page.contracts.filters.focus_chain()[0],
            "table": page.contracts.table,
            "next": page.contracts.next_button,
            "open": page.contracts.detail.open_file_button,
        }.items()
    }
    assert positions["party"] < positions["table"] < positions["next"] < positions["open"]


def test_the_switch_texts_follow_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _invoices, _contracts = _page(qtbot, catalog)
    catalog.set_language("vi")
    try:
        assert _radio(page, SHOW_CONTRACTS).text() == catalog.t("documents.contracts")
        assert _radio(page, SHOW_CONTRACTS).text() != "Contracts"
    finally:
        catalog.set_language("en")


def test_closing_the_tab_stops_both_lists_from_redrawing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(InvoicesPage, "redraw", lambda self: calls.append("invoices"))
    monkeypatch.setattr(ContractsPage, "redraw", lambda self: calls.append("contracts"))
    page, _invoices_source, _contracts_source = _page(qtbot)
    _radio(page, SHOW_CONTRACTS).click()
    calls.clear()
    page.dispose()
    page.invoices._vm.reset_filters()
    assert page.contracts is not None
    page.contracts._vm.reset_filters()
    assert calls == []
