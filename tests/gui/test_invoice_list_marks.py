"""The list of the Invoices tab with XML invoices and PDF or scan records together (M15-T36): the
columns and their order, the cells of an XML row (unchanged), the source, the amounts to check and
the copies of a record, the mark of a total not settled yet, and the totals lines. Fictional rows.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from docsearch.domain.invoice_list import InvoiceRow, InvoiceSource
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_views import TotalsRow, row_of
from docsearch.gui.views import contract_table
from docsearch.gui.views.invoice_table import (
    COPIES_COLUMN,
    CURRENCY_COLUMN,
    DETAIL_ONLY_COLUMNS,
    FLAGS_COLUMN,
    PDF_COLUMN,
    TO_CHECK_COLUMN,
    TOTAL_COLUMN,
    InvoiceListModel,
    InvoiceTableView,
    totals_text,
)
from docsearch.gui.views.table_marks import UNSETTLED_MARK
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import english_catalog
from tests.gui.test_invoice_records_vm import record
from tests.gui.test_invoices_vm import summary, xml_row

pytestmark = pytest.mark.gui

HEADERS_EN = (
    "Source",
    "Date",
    "Number",
    "Seller",
    "Buyer",
    "Total",
    "Currency",
    "To check",
    "Copies",
    "Problems",
    "PDF",
)


def _model(catalog: Catalog, *rows: InvoiceRow) -> InvoiceListModel:
    model = InvoiceListModel(catalog)
    model.set_rows([row_of(row) for row in rows])
    return model


def _cells(model: InvoiceListModel, row: int) -> list[str]:
    return [str(model.data(model.index(row, column))) for column in range(model.columnCount())]


def test_the_list_runs_the_source_first_and_then_the_checks_and_the_copies(qtbot: QtBot) -> None:
    model = _model(english_catalog())
    headers = [
        model.headerData(column, Qt.Orientation.Horizontal) for column in range(model.columnCount())
    ]
    assert headers == list(HEADERS_EN)


def test_an_xml_row_keeps_the_cells_it_had_and_shows_no_check_or_copy(qtbot: QtBot) -> None:
    catalog = english_catalog()
    model = _model(catalog, xml_row(summary(12, flags=("total",), pdf=9)))
    cells = _cells(model, 0)
    view = row_of(xml_row(summary(12, flags=("total",), pdf=9)))
    assert cells[0] == "XML"
    assert cells[1:6] == [
        view.date_text,
        view.number_text,
        view.seller,
        view.buyer,
        view.total_text,
    ]
    assert cells[6] == view.currency
    assert cells[FLAGS_COLUMN] == "!"
    assert cells[PDF_COLUMN] == "✓"
    assert cells[TO_CHECK_COLUMN] == ""
    assert cells[COPIES_COLUMN] == ""


def test_a_record_shows_its_source_its_amounts_to_check_and_its_copies(qtbot: QtBot) -> None:
    model = _model(english_catalog(), record(31, checks=2, copies=1))
    cells = _cells(model, 0)
    assert cells[0] == "PDF"
    assert cells[TO_CHECK_COLUMN] == "2"
    assert cells[COPIES_COLUMN] == "1"


def test_a_zero_count_is_an_empty_cell(qtbot: QtBot) -> None:
    model = _model(english_catalog(), record(32))
    cells = _cells(model, 0)
    assert cells[TO_CHECK_COLUMN] == ""
    assert cells[COPIES_COLUMN] == ""


def test_a_total_not_settled_yet_has_the_mark_and_a_tooltip(qtbot: QtBot) -> None:
    catalog = english_catalog()
    model = _model(catalog, record(31, checks=1))
    index = model.index(0, TOTAL_COLUMN)
    total = format_amount(Decimal("1000"), "VND")
    assert model.data(index) == total + UNSETTLED_MARK
    assert model.data(index, Qt.ItemDataRole.ToolTipRole) == catalog.t("invoices.unsettled_tip")


def test_a_settled_total_has_no_mark_and_no_tooltip(qtbot: QtBot) -> None:
    model = _model(english_catalog(), record(31))
    index = model.index(0, TOTAL_COLUMN)
    assert not str(model.data(index)).endswith(UNSETTLED_MARK)
    assert model.data(index, Qt.ItemDataRole.ToolTipRole) is None


def test_a_missing_total_is_an_empty_cell_and_takes_no_mark(qtbot: QtBot) -> None:
    model = _model(english_catalog(), record(33, total=None, checks=1))
    index = model.index(0, TOTAL_COLUMN)
    assert model.data(index) == ""
    assert model.data(index, Qt.ItemDataRole.ToolTipRole) is None


def test_the_check_count_has_its_tooltip(qtbot: QtBot) -> None:
    catalog = english_catalog()
    model = _model(catalog, record(31, checks=2))
    tip = model.data(model.index(0, TO_CHECK_COLUMN), Qt.ItemDataRole.ToolTipRole)
    assert tip == catalog.t("invoices.to_check_tip", count=2)


def test_the_mark_is_one_constant_for_the_contracts_and_the_invoices_lists() -> None:
    assert contract_table.UNSETTLED_MARK is UNSETTLED_MARK
    assert UNSETTLED_MARK == " ?"


def test_the_columns_the_detail_shows_hide_beside_the_page_pane(qtbot: QtBot) -> None:
    model = _model(english_catalog())
    table = InvoiceTableView(model)
    qtbot.addWidget(table)
    table.fit_beside_pane(True)
    assert {column for column in range(model.columnCount()) if table.isColumnHidden(column)} == set(
        DETAIL_ONLY_COLUMNS
    )
    assert CURRENCY_COLUMN in DETAIL_ONLY_COLUMNS
    table.fit_beside_pane(False)
    assert not any(table.isColumnHidden(column) for column in range(model.columnCount()))


# --- totals lines ----------------------------------------------------------------------------


def _totals(
    *, to_check: int = 0, copies: int = 0, count: int = 2, currency: str = "VND"
) -> TotalsRow:
    return TotalsRow(
        currency=currency,
        count=count,
        subtotal_text=format_amount(Decimal("2000"), currency),
        vat_text=format_amount(Decimal("200"), currency),
        total_text=format_amount(Decimal("2200"), currency),
        to_check=to_check,
        copies=copies,
    )


def test_a_list_of_xml_invoices_gives_exactly_today_s_totals_text(qtbot: QtBot) -> None:
    catalog = english_catalog()
    text = totals_text(catalog, (_totals(),))
    expected = catalog.t(
        "invoices.totals",
        currency="VND",
        count=2,
        subtotal=format_amount(Decimal("2000"), "VND"),
        vat=format_amount(Decimal("200"), "VND"),
        total=format_amount(Decimal("2200"), "VND"),
    )
    assert text == expected


def test_each_currency_with_amounts_to_check_gets_its_own_line_after_the_totals(
    qtbot: QtBot,
) -> None:
    catalog = english_catalog()
    text = totals_text(catalog, (_totals(to_check=2), _totals(currency="USD", to_check=0)))
    lines = text.split("\n")
    # The totals of each currency come first; the amounts to check follow them, one line each.
    assert len(lines) == 3
    assert lines[0].startswith("VND:") and lines[1].startswith("USD:")
    assert lines[2] == catalog.t("invoices.totals_to_check", currency="VND", count=2)
    assert lines[2] == "VND: amounts to check, not added to the totals: 2"


def test_one_line_says_the_copies_count_once(qtbot: QtBot) -> None:
    catalog = english_catalog()
    text = totals_text(catalog, (_totals(copies=1), _totals(currency="USD", copies=0)))
    assert text.split("\n")[-1] == "Copies of the same invoice count once in the totals."
    assert text.count("Copies of the same invoice") == 1


def test_one_line_says_how_many_invoices_have_no_currency(qtbot: QtBot) -> None:
    catalog = english_catalog()
    text = totals_text(catalog, (_totals(),), without_currency=3)
    assert text.split("\n")[-1] == "Invoices with a total but no currency, not in the totals: 3"


def test_the_extra_lines_are_added_only_when_not_zero(qtbot: QtBot) -> None:
    catalog = english_catalog()
    assert "\n" not in totals_text(catalog, (_totals(),), without_currency=0)
    full = totals_text(catalog, (_totals(to_check=1, copies=1),), without_currency=1)
    assert len(full.split("\n")) == 4


@pytest.mark.parametrize("source", [InvoiceSource.PDF, InvoiceSource.SCAN])
def test_a_record_source_has_its_own_name_in_the_list(qtbot: QtBot, source: InvoiceSource) -> None:
    catalog = english_catalog()
    model = _model(catalog, record(31, source=source))
    assert model.data(model.index(0, 0)) == catalog.t(f"invoices.source_{source.value}")
