"""The Invoices tab in a real window of 1366 x 768 (M15-T36, fix round 1): with 50 rows and all five
totals lines, a record opens with its header and its first field whole; while the page pane shows,
the list keeps at least 3 whole rows, or 2 with the correction line open, and the selected row is
whole in both cases. The totals text is hidden while the page pane shows. Fictional rows only."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.document_fields import DocumentField
from docsearch.domain.invoice import InvoiceFlag
from docsearch.domain.invoice_list import InvoiceListTotals, InvoiceListTotalsReport
from docsearch.gui.object_names import INVOICE_RECORD_FIELDS
from docsearch.gui.theme import apply_theme, apply_theme_fonts, load_fonts
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import TAB_INVOICES
from tests.gui.search_fakes import sync_runner
from tests.gui.test_contracts_page import FakeLayout, FakePassageService
from tests.gui.test_contracts_vm import _read
from tests.gui.test_invoice_records_vm import record, record_detail, record_ref
from tests.gui.test_invoices_page import _window
from tests.gui.test_invoices_vm import FakeInvoiceSource, summary

pytestmark = pytest.mark.gui

WIDTH = 1366
HEIGHT = 768
ROWS = 50
RECORD = 31
COPY = 32


def _totals() -> InvoiceListTotalsReport:
    """Five totals lines: two currency totals, one amount to check, copies, no currency."""
    usd = InvoiceListTotals(
        currency="USD",
        count=2,
        subtotal=Decimal("100"),
        vat_total=Decimal("10"),
        total=Decimal("110"),
        to_check=1,
        copies=0,
    )
    vnd = InvoiceListTotals(
        currency="VND",
        count=20,
        subtotal=Decimal("1000"),
        vat_total=Decimal("100"),
        total=Decimal("1100"),
        to_check=0,
        copies=1,
    )
    return InvoiceListTotalsReport(lines=(usd, vnd), without_currency=3)


def _source() -> FakeInvoiceSource:
    xml = tuple(summary(number) for number in range(1, ROWS))
    return FakeInvoiceSource(
        xml,
        records=(record(RECORD, checks=1, copies=1),),
        record_details={RECORD: record_detail(RECORD, checks=1, copies=(COPY,))},
        totals_report=_totals(),
    )


def _tall_source() -> FakeInvoiceSource:
    """The same list, the record of a real one: a problem sentence in the header and a first
    field with all four lines (its title, the value in use, the passage as written, the reason)."""
    detail = record_detail(RECORD, checks=1)
    first = DocumentField(
        _read("total_in_words", "Fictional amount in words", reasons=("labelled",))
    )
    stored = detail.stored
    tall_record = replace(stored.record, fields=(first, *stored.record.fields))
    tall = replace(
        detail,
        stored=replace(stored, record=tall_record),
        path=Path("Invoices") / "fictional-invoice-mix-00.pdf",
        flags=(InvoiceFlag("issue_date", "date.future"),),
    )
    xml = tuple(summary(number) for number in range(1, ROWS))
    return FakeInvoiceSource(
        xml,
        records=(record(RECORD, checks=1, copies=1),),
        record_details={RECORD: tall},
        totals_report=_totals(),
    )


@pytest.fixture(autouse=True)
def restore_app_look(qtbot: QtBot) -> Iterator[None]:
    """Put the style, palette, font and stylesheet of the application back after each test: the
    real fonts of these tests must not change the look of the tests that run after them."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    style = app.style().name()
    palette = QPalette(app.palette())
    font = QFont(app.font())
    sheet = app.styleSheet()
    yield
    app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)
    app.setStyleSheet(sheet)


def _bundled_fonts() -> None:
    """The app's start-up fonts (base style, bundled fonts, theme): label heights depend on them."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    apply_theme(app)
    apply_theme_fonts(app, load_fonts(QFontDatabase()))


def _open_record(
    qtbot: QtBot, source: FakeInvoiceSource | None = None, *, vietnamese: bool = False
) -> InvoicesPage:
    """The window of 1366 x 768 with the record selected, no field chosen."""
    _bundled_fonts()
    passage = PassageViewModel(
        service=FakePassageService(), layout=FakeLayout(), runner=sync_runner
    )
    window, vm = _window(
        qtbot, source or _source(), passage=passage, page_size=ROWS, vietnamese=vietnamese
    )
    window.resize(WIDTH, HEIGHT)
    window.show_tab(TAB_INVOICES)
    qtbot.waitExposed(window)
    vm.refresh()
    vm.select(record_ref(RECORD))
    _settle()
    page = window.findChild(InvoicesPage)
    assert page is not None
    return page


def _settle() -> None:
    """Two passes of the event loop let the window lay out what has changed."""
    for _ in range(2):
        QApplication.processEvents()


def _inside(widget: QWidget, viewport: QWidget) -> bool:
    """True when the whole widget lies in the visible part of ``viewport``."""
    top = widget.mapTo(viewport, widget.rect().topLeft()).y()
    return top >= 0 and top + widget.height() <= viewport.height()


def _whole_rows(page: InvoicesPage) -> list[int]:
    """The rows of the list that lie whole in its visible part."""
    table = page.table
    height = table.viewport().height()
    return [
        row
        for row in range(table.model().rowCount())
        if table.rowViewportPosition(row) >= 0
        and table.rowViewportPosition(row) + table.rowHeight(row) <= height
    ]


def _selected_whole(page: InvoicesPage) -> bool:
    selected = page.table.selectionModel().selectedRows()
    assert selected, "a record must be selected"
    return selected[0].row() in _whole_rows(page)


def test_a_record_opens_with_its_header_and_first_field_whole_in_the_window(qtbot: QtBot) -> None:
    page = _open_record(qtbot)
    assert page.detail_area.shows_record
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    viewport = scroll.viewport()
    assert _inside(page.record.header, viewport)
    assert _inside(page.record.field_rows()[0], viewport)


def _all_text_inside(widget: QWidget, viewport: QWidget) -> bool:
    """True when every text line shown under ``widget`` lies whole in ``viewport``."""
    labels = [
        label for label in widget.findChildren(QLabel) if label.text() and label.isVisibleTo(widget)
    ]
    return bool(labels) and all(_inside(label, viewport) for label in labels)


def test_the_header_and_first_field_text_is_whole_with_a_real_record_at_1366_by_768(
    qtbot: QtBot,
) -> None:
    page = _open_record(qtbot, _tall_source(), vietnamese=True)
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    viewport = scroll.viewport()
    assert _all_text_inside(page.record.header, viewport)
    assert _all_text_inside(page.record.field_rows()[0], viewport)


def test_the_list_keeps_three_whole_rows_with_a_record_open(qtbot: QtBot) -> None:
    page = _open_record(qtbot)
    assert len(_whole_rows(page)) >= 3
    assert _selected_whole(page)


def test_the_list_keeps_two_whole_rows_and_the_selected_row_with_the_correction_open(
    qtbot: QtBot,
) -> None:
    page = _open_record(qtbot)
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    qtbot.mouseClick(page.record.field_rows()[0], Qt.MouseButton.LeftButton)
    _settle()
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_E)
    _settle()
    assert page.record._answers.is_correcting()
    assert len(_whole_rows(page)) >= 2
    assert _selected_whole(page)


def test_the_totals_text_is_hidden_while_the_page_pane_shows_and_back_after(qtbot: QtBot) -> None:
    page = _open_record(qtbot)
    assert page.totals_label.text() != ""
    assert not page.totals_label.isVisibleTo(page)
    page._vm.select(None)
    _settle()
    assert page.totals_label.isVisibleTo(page)
