"""The look of the Invoices tab (M14-T13), offscreen: the plain list and detail tables, the status
pill, the button variants, the cards, and that Open PDF shows at 1366 x 768 with the filters open.

The fakes and fictional data are those of ``test_invoices_page.py``; the theme is the real one in
both sets. Colours are checked on rendered pixels, against the token values.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import cast

import pytest
from PySide6.QtCore import QAbstractTableModel, QPoint, QRect, Qt
from PySide6.QtGui import QFont, QImage, QPalette
from PySide6.QtWidgets import QAbstractItemView, QApplication, QHeaderView, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS, TOKENS, apply_theme
from docsearch.gui.theme.tokens import Tokens, set_active_tokens
from docsearch.gui.views.invoice_table import RIGHT_COLUMNS, TOTAL_COLUMN
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import TAB_INVOICES
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.pill import Tone
from tests.gui.search_fakes import english_catalog
from tests.gui.test_invoices_page import _details, _page, _rows, _window
from tests.gui.test_invoices_vm import FakeInvoiceSource, detail, summary

pytestmark = pytest.mark.gui

WINDOW_SIZE = (1366, 768)
TOKEN_SETS: dict[str, Tokens] = {"light": LIGHT_TOKENS, "dark": DARK_TOKENS}
LEFT_EDGE_PX = 1  # inside the first cell's padding, where no text is drawn
MIN_ROW_PX = 32
RIGHT = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
LEFT = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
CARD_GAP_PX = 8  # inside the 16 px gap between two cards of the detail pane
LINE_NUMBER_COLUMN = 3  # the quantity of a line: a number, so its title sits on the right


@pytest.fixture(params=["light", "dark"])
def themed_app(request: pytest.FixtureRequest) -> Iterator[QApplication]:
    """The application with the real theme of one set; its style, palette, font and sheet return."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = QFont(app.font())
    sheet = app.styleSheet()
    style = app.style().name()
    palette = QPalette(app.palette())
    tokens = TOKEN_SETS[request.param]
    set_active_tokens(tokens)
    apply_theme(app, tokens)
    yield app
    set_active_tokens(LIGHT_TOKENS)
    app.setStyleSheet(sheet)
    if app.style().name() != style:
        app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)


def _is(image: QImage, x: int, y: int, colour: str) -> bool:
    """True when the pixel at (x, y) is ``colour`` (a ``#RRGGBB`` token value)."""
    return image.pixelColor(x, y).name() == colour.lower()


def _header_align(model: QAbstractTableModel, column: int) -> int:
    """The alignment flags the header of ``column`` asks for."""
    role = Qt.ItemDataRole.TextAlignmentRole
    return cast(int, model.headerData(column, Qt.Orientation.Horizontal, role))


def _card_of(widget: QWidget) -> Card | None:
    """The card a widget sits in, or None when it sits in none."""
    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, Card):
        parent = parent.parentWidget()
    return parent if isinstance(parent, Card) else None


def _clean_source() -> FakeInvoiceSource:
    """One invoice without problems (the fake of the existing no-problems test)."""
    clean = replace(detail(3, with_pdf=False), stored=replace(detail(3).stored, flags=()))
    return FakeInvoiceSource((summary(3),), details={3: clean})


def test_list_has_no_grid_and_a_row_line_in_the_token_colour(
    qtbot: QtBot, themed_app: QApplication
) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    page.resize(*WINDOW_SIZE)
    themed_app.processEvents()
    table = page.table
    assert table.showGrid() is False
    image = table.viewport().grab().toImage()
    for row in range(table.model().rowCount()):
        top = table.rowViewportPosition(row)
        bottom = top + table.rowHeight(row) - 1
        assert any(_is(image, LEFT_EDGE_PX, y, TOKENS.border) for y in (bottom - 1, bottom))
        middle = top + table.rowHeight(row) // 2
        for column in range(table.model().columnCount() - 1):
            edge = table.columnViewportPosition(column) + table.columnWidth(column) - 1
            assert not _is(image, edge, middle, TOKENS.border)


def test_list_rows_are_at_least_32_pixels_high(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    assert all(page.table.rowHeight(row) >= MIN_ROW_PX for row in range(2))


def test_list_header_sits_left_over_text_and_right_over_the_total(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    model = page.table.model()
    aligns = [_header_align(model, column) for column in range(model.columnCount())]
    assert aligns[TOTAL_COLUMN] == RIGHT
    # M15-T36: the columns to check and the copies are numbers too, so they sit on the right.
    assert [a for i, a in enumerate(aligns) if i not in RIGHT_COLUMNS] == [LEFT] * 8
    assert all(aligns[column] == RIGHT for column in RIGHT_COLUMNS)


def test_invoice_tables_carry_the_plain_property_and_no_other_table_does(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    assert page.table.property("plain") == "true"
    assert page.detail.lines_table.property("plain") == "true"
    assert page.detail.rates_table.property("plain") == "true"
    assert page.totals_label.property("plain") is None


def test_detail_tables_have_no_grid_selection_or_focus_and_right_numbers(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    for table in (page.detail.lines_table, page.detail.rates_table):
        assert table.showGrid() is False
        assert table.selectionMode() == QAbstractItemView.SelectionMode.NoSelection
        assert table.focusPolicy() == Qt.FocusPolicy.NoFocus
    lines = page.detail.lines_table
    assert _header_align(lines.model(), LINE_NUMBER_COLUMN) == RIGHT
    assert lines.horizontalHeader().sectionResizeMode(1) == QHeaderView.ResizeMode.Stretch


def test_status_pill_is_danger_with_the_count_for_an_invoice_with_problems(qtbot: QtBot) -> None:
    page, vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    assert vm.selected is not None and vm.selected.flags
    assert page.detail.status.tone == Tone.DANGER
    assert page.detail.status.text() == f"{len(vm.selected.flags)} problem(s) found"


def test_status_pill_is_success_for_an_invoice_without_problems(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, _clean_source())
    page.table.selectRow(0)
    assert page.detail.status.tone == Tone.SUCCESS
    assert page.detail.status.text() == "No problems found"


def test_status_pill_text_follows_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, vm, _opener = _page(
        qtbot, FakeInvoiceSource(_rows(), details=_details()), catalog=catalog
    )
    page.table.selectRow(0)
    assert vm.selected is not None
    count = len(vm.selected.flags)
    catalog.set_language("vi")
    assert page.detail.status.text() == f"Có {count} lỗi"
    assert page.detail.status.tone == Tone.DANGER


def test_status_pill_text_follows_the_language_without_problems(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _vm, _opener = _page(qtbot, _clean_source(), catalog=catalog)
    page.table.selectRow(0)
    catalog.set_language("vi")
    assert page.detail.status.text() == "Không phát hiện lỗi"
    assert page.detail.status.tone == Tone.SUCCESS


def test_buttons_have_the_variants_of_the_brief_and_one_primary(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    assert page.export_button.variant == Variant.SECONDARY
    assert page.prev_button.variant == Variant.GHOST
    assert page.next_button.variant == Variant.GHOST
    assert page.detail.open_pdf_button.variant == Variant.PRIMARY
    assert page.detail.open_xml_button.variant == Variant.SECONDARY
    assert page.detail.folder_button.variant == Variant.SECONDARY
    assert page.filters._reset.variant == Variant.GHOST
    # M15-T36: the buttons of a record's pane are in the hidden page of the stack, not shown.
    shown = [b for b in page.findChildren(ActionButton) if b.isVisibleTo(page)]
    primaries = [b for b in shown if b.variant == Variant.PRIMARY]
    assert primaries == [page.detail.open_pdf_button]


def test_more_filters_toggle_is_a_chip(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    assert page.filters._more.property("role") == "chip"


def test_filter_row_sits_in_a_card(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    assert isinstance(page.filters.parentWidget(), Card)


def test_detail_header_card_holds_title_pill_parties_and_buttons(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    header = _card_of(page.detail.title)
    assert header is not None
    for widget in (
        page.detail.status,
        page.detail.seller,
        page.detail.buyer,
        page.detail.open_pdf_button,
        page.detail.open_xml_button,
        page.detail.folder_button,
    ):
        assert _card_of(widget) is header
    assert _card_of(page.detail.lines_table) not in (None, header)


def test_detail_gap_between_cards_paints_the_page_colour(
    qtbot: QtBot, themed_app: QApplication
) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    page.resize(*WINDOW_SIZE)
    themed_app.processEvents()
    pane = page.detail
    header = _card_of(pane.title)
    assert header is not None
    point = header.mapTo(pane.viewport(), QPoint(4, header.height() + CARD_GAP_PX))
    image = pane.viewport().grab().toImage()
    assert _is(image, point.x(), point.y(), TOKENS.page)


def test_open_pdf_is_visible_without_scrolling_at_1366_by_768(qtbot: QtBot) -> None:
    window, _vm = _window(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    window.resize(*WINDOW_SIZE)
    window.show_tab(TAB_INVOICES)
    page = window.findChild(InvoicesPage)
    assert page is not None
    page.table.selectRow(0)
    page.filters._more.click()
    QApplication.processEvents()
    pane = page.detail
    button = pane.open_pdf_button
    origin = button.mapTo(pane.viewport(), QPoint(0, 0))
    assert page.filters._more.isChecked()
    assert pane.viewport().rect().contains(QRect(origin, button.size()))
