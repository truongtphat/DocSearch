"""The filter row and the folded panel of the Contracts screen (M15-T23), offscreen.

Each control is checked against the view model it calls: the state it sets, and the query the view
model then runs. Text fields apply on Enter or after the debounce, never per key. The view model is
real with a synchronous runner; the source is the fake of the view-model tests. Fictional data.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QLineEdit, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.document_lists import ListSort
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    CONTRACT_FILTER_PARTY,
    CONTRACT_FILTER_TAX_CODE,
    CONTRACT_MORE_FILTERS,
    CONTRACT_NEEDS_CHECKING,
    CONTRACT_RESET,
)
from docsearch.gui.viewmodels.contract_filters import (
    ERROR_AMOUNT,
    ERROR_DATE,
    ERROR_RANGE,
    ContractFilterState,
)
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.contract_filter_panel import ContractFilterPanel
from docsearch.gui.views.filter_fields import DEBOUNCE_MS
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers, FakeContractSource, FakeOpener, detail_of

pytestmark = pytest.mark.gui

ROWS = (detail_of(1), detail_of(2, checks=1))
PAGE = 2
MORE = "More filters"
FEWER = "Fewer filters"


def _panel(
    qtbot: QtBot, catalog: Catalog | None = None
) -> tuple[ContractFilterPanel, ContractsViewModel, FakeContractSource]:
    text = english_catalog() if catalog is None else catalog
    source = FakeContractSource(ROWS)
    vm = ContractsViewModel(
        source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=PAGE
    )
    panel = ContractFilterPanel(vm, text)
    qtbot.addWidget(panel)
    panel.show()
    return panel, vm, source


def _edit(panel: ContractFilterPanel, name: str) -> QLineEdit:
    """The line edit of filter ``name`` (its object name is ``contract-filter-<name>``)."""
    edit = panel._edits[name]
    assert isinstance(edit, QLineEdit)
    return edit


def _type_and_enter(qtbot: QtBot, edit: QLineEdit, text: str) -> None:
    edit.clear()
    qtbot.keyClicks(edit, text)
    qtbot.keyClick(edit, Qt.Key.Key_Return)


def _more(panel: ContractFilterPanel) -> QPushButton:
    button = panel.findChild(QPushButton, CONTRACT_MORE_FILTERS)
    assert button is not None
    assert button.text() in (MORE, FEWER)
    return button


# --- every control reaches the view model ----------------------------------------------------


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("party", "Alpha", "Alpha"),
        ("tax_code", "9900000001", "9900000001"),
    ],
)
def test_row_text_fields_reach_the_view_model_on_enter(
    qtbot: QtBot, name: str, text: str, expected: str
) -> None:
    panel, vm, source = _panel(qtbot)
    _type_and_enter(qtbot, _edit(panel, name), text)
    assert getattr(vm.filters, name) == expected
    assert getattr(source.list_queries[-1], name) == expected


def test_the_row_objects_are_named(qtbot: QtBot) -> None:
    panel, _vm, _source = _panel(qtbot)
    assert panel.findChild(QLineEdit, CONTRACT_FILTER_PARTY) is _edit(panel, "party")
    assert panel.findChild(QLineEdit, CONTRACT_FILTER_TAX_CODE) is _edit(panel, "tax_code")
    assert panel.findChild(QCheckBox, CONTRACT_NEEDS_CHECKING) is not None


def test_only_contracts_to_check_reaches_the_query(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    checkbox = panel.findChild(QCheckBox, CONTRACT_NEEDS_CHECKING)
    assert checkbox is not None
    checkbox.click()
    assert vm.filters.needs_checking is True
    assert source.list_queries[-1].needs_checking is True


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("value_min", "1000", Decimal("1000")),
        ("value_max", "5000.5", Decimal("5000.5")),
    ],
)
def test_value_fields_reach_the_query_as_numbers(
    qtbot: QtBot, name: str, text: str, expected: Decimal
) -> None:
    panel, vm, source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, name), text)
    assert getattr(vm.filters, name) == text
    assert getattr(source.list_queries[-1], name) == expected


def test_the_day_fields_and_the_currency_reach_the_view_model(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, "date_from"), "2026-01-01")
    _type_and_enter(qtbot, _edit(panel, "date_to"), "2026-03-31")
    _type_and_enter(qtbot, _edit(panel, "end_from"), "2027-01-01")
    _type_and_enter(qtbot, _edit(panel, "end_to"), "2027-12-31")
    _type_and_enter(qtbot, _edit(panel, "currency"), "usd")
    assert vm.filters.date_from == "2026-01-01"
    assert vm.filters.end_to == "2027-12-31"
    assert vm.filters.currency == "usd"
    assert vm.filters.value_min == ""


def test_the_sort_list_reaches_the_query(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    box = panel.findChild(QComboBox)
    assert box is not None
    box.setCurrentIndex(2)
    assert vm.filters.sort is ListSort.VALUE_DESC
    assert source.list_queries[-1].sort is ListSort.VALUE_DESC


# --- Enter and the debounce ------------------------------------------------------------------


def test_typing_alone_waits_for_the_debounce(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    before = len(source.list_queries)
    qtbot.keyClicks(_edit(panel, "party"), "Alp")
    assert vm.filters.party == ""
    assert len(source.list_queries) == before
    qtbot.waitUntil(lambda: vm.filters.party == "Alp", timeout=DEBOUNCE_MS * 10)
    assert len(source.list_queries) == before + 1


def test_dispose_stops_a_pending_debounce(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    qtbot.keyClicks(_edit(panel, "party"), "Alp")
    panel.dispose()
    qtbot.wait(DEBOUNCE_MS + 100)
    assert vm.filters.party == ""


# --- refused values --------------------------------------------------------------------------


def test_a_bad_value_shows_its_message_and_keeps_the_typed_text(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    _more(panel).click()
    before = len(source.list_queries)
    _type_and_enter(qtbot, _edit(panel, "value_min"), "12a")
    assert vm.filter_error == ERROR_AMOUNT
    assert panel._error.isHidden() is False
    assert panel._error.text() == english_catalog().t(ERROR_AMOUNT)
    assert _edit(panel, "value_min").text() == "12a"
    assert len(source.list_queries) == before


def test_a_bad_day_shows_its_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, "end_to"), "2026-02-31")
    assert vm.filter_error == ERROR_DATE
    assert panel._error.text() == english_catalog().t(ERROR_DATE)


def test_a_range_that_does_not_fit_shows_the_range_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, "value_min"), "9000")
    _type_and_enter(qtbot, _edit(panel, "value_max"), "10")
    assert vm.filter_error == ERROR_RANGE
    assert panel._error.text() == english_catalog().t(ERROR_RANGE)


def test_a_valid_value_clears_the_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, "value_min"), "12a")
    _type_and_enter(qtbot, _edit(panel, "value_min"), "12")
    assert vm.filter_error is None
    assert panel._error.isHidden() is True


# --- redraw, reset and the folded panel ------------------------------------------------------


def test_redraw_shows_the_state_of_the_view_model(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    vm.set_filters(
        replace(ContractFilterState(), party="Gamma", needs_checking=True, sort=ListSort.END_ASC)
    )
    assert _edit(panel, "party").text() == "Gamma"
    checkbox = panel.findChild(QCheckBox, CONTRACT_NEEDS_CHECKING)
    assert checkbox is not None and checkbox.isChecked() is True
    sort = panel.findChild(QComboBox)
    assert sort is not None and sort.currentIndex() == 4


def test_reset_clears_every_field_and_the_filters(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, _edit(panel, "party"), "Alp")
    _type_and_enter(qtbot, _edit(panel, "currency"), "usd")
    reset = panel.findChild(QPushButton, CONTRACT_RESET)
    assert reset is not None
    reset.click()
    assert vm.filters == ContractFilterState()
    assert _edit(panel, "party").text() == ""
    assert _edit(panel, "currency").text() == ""


def test_more_filters_folds_and_unfolds_the_panel(qtbot: QtBot) -> None:
    panel, _vm, _source = _panel(qtbot)
    assert panel._panel.isVisible() is False
    assert _more(panel).text() == MORE
    _more(panel).click()
    assert panel._panel.isVisible() is True
    assert _more(panel).text() == FEWER


def test_language_switch_relabels_the_labels_and_keeps_the_typed_text(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel, _vm, _source = _panel(qtbot, catalog)
    qtbot.keyClicks(_edit(panel, "party"), "Alp")
    catalog.set_language("vi")
    try:
        labels = [label.text() for label in panel.findChildren(QLabel)]
        assert catalog.t("contracts.label_party") in labels
        assert _edit(panel, "party").text() == "Alp"
    finally:
        catalog.set_language("en")


def test_the_focus_chain_starts_with_the_row(qtbot: QtBot) -> None:
    panel, _vm, _source = _panel(qtbot)
    chain = panel.focus_chain()
    assert chain[0] is _edit(panel, "party")
    assert chain[1] is _edit(panel, "tax_code")
    assert chain[2] is panel.findChild(QCheckBox, CONTRACT_NEEDS_CHECKING)


def test_enter_in_the_row_applies_at_once(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    qtbot.keyClicks(_edit(panel, "party"), "Alp")
    qtbot.keyClick(_edit(panel, "party"), Qt.Key.Key_Return)
    assert vm.filters.party == "Alp"
