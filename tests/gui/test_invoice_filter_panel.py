"""The filter row and folded panel of the Invoices tab (M13-T11), offscreen.

Each control is checked against the view model it calls: the state it sets, and the query the view
model then runs. Text fields apply on Enter or after the debounce, never per key. The view model
is real with a synchronous runner; the source is the fake of the view-model tests. Fictional data.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QComboBox, QLabel, QLineEdit
from pytestqt.qtbot import QtBot

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.search_spec import Period
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_filters import (
    ERROR_AMOUNT,
    ERROR_DATE,
    ERROR_RANGE,
    InvoiceFilterState,
)
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.invoice_filter_panel import DEBOUNCE_MS, InvoiceFilterPanel
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_invoices_vm import FakeAnswers, FakeInvoiceSource, FakeOpener, summary

pytestmark = pytest.mark.gui

ROWS = (summary(1), summary(2))
PAGE = 2
MORE = "More filters"
FEWER = "Fewer filters"
ERROR_AMOUNT_TEXT = "A total must be a plain number such as 1000 or 1000.50."
ERROR_DATE_TEXT = "A date must be a real day written as YYYY-MM-DD."


def _panel(
    qtbot: QtBot, catalog: Catalog | None = None
) -> tuple[InvoiceFilterPanel, InvoicesViewModel, FakeInvoiceSource]:
    text = english_catalog() if catalog is None else catalog
    source = FakeInvoiceSource(ROWS)
    vm = InvoicesViewModel(
        source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=PAGE
    )
    panel = InvoiceFilterPanel(vm, text)
    qtbot.addWidget(panel)
    panel.show()
    return panel, vm, source


def _type_and_enter(qtbot: QtBot, edit: QLineEdit, text: str) -> None:
    qtbot.keyClicks(edit, text)
    qtbot.keyClick(edit, Qt.Key.Key_Return)


def _more(panel: InvoiceFilterPanel) -> QAbstractButton:
    for button in panel.findChildren(QAbstractButton):
        if button.text() in (MORE, FEWER):
            return button
    raise AssertionError("no toggle of the folded panel")


# --- every control reaches the view model ----------------------------------------------------


@pytest.mark.parametrize(
    ("field", "text", "expected"),
    [
        ("seller", "Seller Alpha", "Seller Alpha"),
        ("buyer", "Buyer Beta", "Buyer Beta"),
        ("tax_code", "9900000001", "9900000001"),
    ],
)
def test_row_text_field_reaches_the_view_model_on_enter(
    qtbot: QtBot, field: str, text: str, expected: str
) -> None:
    panel, vm, source = _panel(qtbot)
    _type_and_enter(qtbot, panel._edits[field], text)
    assert getattr(vm.filters, field) == expected
    assert getattr(source.list_queries[-1], field) == expected


def test_flagged_box_reaches_the_view_model(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    box = panel.findChild(QCheckBox)
    assert box is not None
    box.click()
    assert vm.filters.flagged_only is True
    assert source.list_queries[-1].flagged_only is True


def test_period_combo_reaches_the_view_model(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    panel._period.setCurrentIndex(3)
    assert vm.filters.period is Period.THIS_MONTH
    assert source.list_queries[-1].period is Period.THIS_MONTH
    panel._period.setCurrentIndex(0)
    assert vm.filters.period is None


def test_sort_combo_reaches_the_view_model(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    panel._sort.setCurrentIndex(2)
    assert vm.filters.sort is InvoiceSort.TOTAL_DESC
    assert source.list_queries[-1].sort is InvoiceSort.TOTAL_DESC


@pytest.mark.parametrize(
    ("field", "text"),
    [
        ("total_min", "1000"),
        ("total_max", "5000.5"),
        ("date_from", "2026-01-01"),
        ("date_to", "2026-03-31"),
        ("currency", "usd"),
    ],
)
def test_panel_text_fields_reach_the_view_model(qtbot: QtBot, field: str, text: str) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits[field], text)
    assert getattr(vm.filters, field) == text


def test_amounts_and_currency_reach_the_query_as_numbers_and_codes(qtbot: QtBot) -> None:
    panel, _vm, source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits["total_min"], "1000.50")
    _type_and_enter(qtbot, panel._edits["currency"], "usd")
    query = source.list_queries[-1]
    assert query.total_min == Decimal("1000.50")
    assert query.currency == "USD"


# --- Enter and the debounce ------------------------------------------------------------------


def test_typing_alone_waits_for_the_debounce(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    before = len(source.list_queries)
    qtbot.keyClicks(panel._edits["seller"], "Alp")
    assert vm.filters.seller == ""
    assert len(source.list_queries) == before
    qtbot.waitUntil(lambda: vm.filters.seller == "Alp", timeout=DEBOUNCE_MS * 10)
    assert len(source.list_queries) == before + 1


def test_debounce_runs_one_search_for_a_burst_of_keys(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    before = len(source.list_queries)
    qtbot.keyClicks(panel._edits["seller"], "Alpha")
    qtbot.keyClicks(panel._edits["seller"], " Beta")
    qtbot.waitUntil(lambda: vm.filters.seller == "Alpha Beta", timeout=DEBOUNCE_MS * 10)
    assert len(source.list_queries) == before + 1


def test_enter_applies_at_once(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    qtbot.keyClicks(panel._edits["seller"], "Alp")
    qtbot.keyClick(panel._edits["seller"], Qt.Key.Key_Return)
    assert vm.filters.seller == "Alp"


def test_dispose_stops_a_pending_debounce(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    qtbot.keyClicks(panel._edits["seller"], "Alp")
    panel.dispose()
    qtbot.wait(DEBOUNCE_MS + 100)
    assert vm.filters.seller == ""


# --- refused values --------------------------------------------------------------------------


def test_a_bad_amount_shows_its_message_and_keeps_the_typed_text(qtbot: QtBot) -> None:
    panel, vm, source = _panel(qtbot)
    _more(panel).click()
    before = len(source.list_queries)
    _type_and_enter(qtbot, panel._edits["total_min"], "12a")
    assert vm.filter_error == ERROR_AMOUNT
    assert panel._error.isHidden() is False
    assert panel._error.text() == ERROR_AMOUNT_TEXT
    assert panel._edits["total_min"].text() == "12a"
    assert len(source.list_queries) == before


def test_a_bad_date_shows_its_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits["date_from"], "2026-02-31")
    assert vm.filter_error == ERROR_DATE
    assert panel._error.text() == ERROR_DATE_TEXT


def test_a_range_that_does_not_fit_shows_the_range_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits["total_min"], "9000")
    _type_and_enter(qtbot, panel._edits["total_max"], "10")
    assert vm.filter_error == ERROR_RANGE
    assert panel._error.text() == english_catalog().t(ERROR_RANGE)


def test_a_valid_value_clears_the_message(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits["total_min"], "12a")
    panel._edits["total_min"].clear()
    _type_and_enter(qtbot, panel._edits["total_min"], "12")
    assert vm.filter_error is None
    assert panel._error.isHidden() is True


# --- redraw and reset ------------------------------------------------------------------------


def test_redraw_does_not_overwrite_a_field_still_being_typed(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    qtbot.keyClicks(panel._edits["seller"], "Al")
    vm.set_filters(replace(vm.filters, buyer="Beta"))
    assert panel._edits["seller"].text() == "Al"
    assert panel._edits["buyer"].text() == "Beta"
    qtbot.keyClick(panel._edits["seller"], Qt.Key.Key_Return)


def test_redraw_shows_the_state_of_the_view_model(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    vm.set_filters(
        InvoiceFilterState(seller="Gamma", flagged_only=True, sort=InvoiceSort.SELLER_ASC)
    )
    assert panel._edits["seller"].text() == "Gamma"
    assert panel._flagged.isChecked() is True
    assert panel._sort.currentIndex() == 4


def test_reset_clears_every_field_and_the_filters(qtbot: QtBot) -> None:
    panel, vm, _source = _panel(qtbot)
    _more(panel).click()
    _type_and_enter(qtbot, panel._edits["seller"], "Alp")
    _type_and_enter(qtbot, panel._edits["currency"], "usd")
    panel._reset.click()
    assert vm.filters == InvoiceFilterState()
    assert panel._edits["seller"].text() == ""
    assert panel._edits["currency"].text() == ""


def test_more_filters_folds_and_unfolds_the_panel(qtbot: QtBot) -> None:
    panel, _vm, _source = _panel(qtbot)
    assert panel._panel.isVisible() is False
    assert _more(panel).text() == MORE
    _more(panel).click()
    assert panel._panel.isVisible() is True
    assert _more(panel).text() == FEWER
    _more(panel).click()
    assert panel._panel.isVisible() is False


def test_language_switch_relabels_the_combos_and_keeps_the_index(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel, _vm, _source = _panel(qtbot, catalog)
    panel._period.setCurrentIndex(2)
    catalog.set_language("vi")
    try:
        assert panel._period.itemText(0) == catalog.t("advanced.period_any")
        assert panel._period.currentIndex() == 2
        assert panel._sort.itemText(0) == catalog.t("invoices.sort_date_desc")
        assert panel._sort.itemText(0) != "Newest first"
        labels = [label.text() for label in panel.findChildren(QLabel)]
        assert catalog.t("invoices.label_seller") in labels
    finally:
        catalog.set_language("en")


def test_the_period_and_sort_lists_hold_every_value(qtbot: QtBot) -> None:
    panel, _vm, _source = _panel(qtbot)
    period_box = panel.findChildren(QComboBox)
    counts = sorted(box.count() for box in period_box)
    assert counts == sorted([len(Period) + 1, len(InvoiceSort)])
