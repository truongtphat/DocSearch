"""The Invoices tab page (M13-T11), offscreen: rows, totals, paging, selection, detail, actions,
export, language switch, width, keyboard order, and the main window's tab.

The view model is real (``InvoicesViewModel`` with a synchronous runner). Most tests use the fake
source of the view-model tests; the export test uses the real ``InvoiceService`` over the synthetic
e-invoice set. Paths and tax codes are fictional.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import QAbstractButton, QLabel, QMenu, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.invoice import CurrencyTotals, InvoiceSummary
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.invoice_filter_panel import InvoiceFilterPanel
from docsearch.gui.views.invoice_table import (
    DATE_COLUMN,
    FLAGS_COLUMN,
    PDF_COLUMN,
    SELLER_COLUMN,
)
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import TAB_INVOICES, MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.export import ExportError, TargetExistsError
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.status import StatusService
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import (
    DeferredRunner,
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_invoice_records_vm import ALL, path_of, record, record_detail
from tests.gui.test_invoices_vm import (
    PDF,
    XML,
    FakeAnswers,
    FakeInvoiceSource,
    FakeOpener,
    detail,
    summary,
)
from tests.support.invoice_index import index_dataset, migrated_connector

pytestmark = pytest.mark.gui

TODAY = date(2026, 3, 20)
MAX_WIDTH_PX = 1280
PAGE_SIZE = 2
LOADING = "Loading…"
EMPTY = "No invoices match the filters."
ChooseFile = Callable[[QWidget], Path | None]


@pytest.fixture(scope="module")
def invoice_service(tmp_path_factory: pytest.TempPathFactory) -> InvoiceListService:
    """The real list service over the synthetic e-invoice set, indexed once for this module."""
    base = tmp_path_factory.mktemp("invoices_page")
    connect = migrated_connector(base / "index.db")
    index_dataset(base / "docs", connect)
    return InvoiceListService(connect, today=lambda: TODAY, index_exists=lambda: True)


def _page(
    qtbot: QtBot,
    source: FakeInvoiceSource | InvoiceListService,
    *,
    catalog: Catalog | None = None,
    runner: Runner = sync_runner,
    choose: ChooseFile | None = None,
    opener: FakeOpener | None = None,
    show: bool = True,
) -> tuple[InvoicesPage, InvoicesViewModel, FakeOpener]:
    text = english_catalog() if catalog is None else catalog
    fake_opener = FakeOpener() if opener is None else opener
    vm = InvoicesViewModel(
        source, FakeAnswers(), fake_opener, text, runner=runner, page_size=PAGE_SIZE
    )
    page = InvoicesPage(vm, text, choose_file=choose)
    qtbot.addWidget(page)
    if show:
        page.show()
    return page, vm, fake_opener


def _button(page: QWidget, text: str) -> QAbstractButton:
    for button in page.findChildren(QAbstractButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no button with the text {text!r}")


def _rows() -> tuple[InvoiceSummary, ...]:
    return (
        summary(1, flags=("total",), pdf=9),
        summary(2, seller="Seller Gamma"),
    )


def _totals(currency: str = "VND", count: int = 2) -> CurrencyTotals:
    return CurrencyTotals(
        currency=currency,
        count=count,
        subtotal=Decimal("2000"),
        vat_total=Decimal("200"),
        total=Decimal("2200"),
    )


def _details() -> dict[int, InvoiceDetail]:
    return {1: detail(1), 2: detail(2, with_pdf=False)}


def _many(count: int) -> tuple[InvoiceSummary, ...]:
    return tuple(summary(number) for number in range(1, count + 1))


def _focus_order(start: QWidget) -> list[QWidget]:
    """The widgets in Tab order, from ``start`` once round."""
    order = [start]
    current = start.nextInFocusChain()
    while current is not start and len(order) < 200:
        order.append(current)
        current = current.nextInFocusChain()
    return order


# --- rows, badges, totals, empty and loading ------------------------------------------------


def test_rows_show_badges_pdf_mark_and_totals_line(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), totals=(_totals(),))
    page, _vm, _opener = _page(qtbot, source)
    model = page.table.model()
    assert model.rowCount() == 2
    assert model.data(model.index(0, FLAGS_COLUMN)) == "!"
    assert model.data(model.index(1, FLAGS_COLUMN)) == ""
    assert model.data(model.index(0, PDF_COLUMN)) == "✓"
    assert model.data(model.index(1, PDF_COLUMN)) == ""
    assert model.data(model.index(0, SELLER_COLUMN)) == "Seller Alpha"
    assert page.totals_label.isHidden() is False
    expected = english_catalog().t(
        "invoices.totals",
        currency="VND",
        count=2,
        subtotal=format_amount(Decimal("2000"), "VND"),
        vat=format_amount(Decimal("200"), "VND"),
        total=format_amount(Decimal("2200"), "VND"),
    )
    assert page.totals_label.text() == expected


def test_one_totals_line_per_currency(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), totals=(_totals("VND"), _totals("USD", 1)))
    page, _vm, _opener = _page(qtbot, source)
    lines = page.totals_label.text().split("\n")
    assert len(lines) == 2
    assert lines[0].startswith("VND:")
    assert lines[1].startswith("USD:")


def test_empty_list_shows_the_empty_text_and_no_table(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(()))
    assert page.status_label.text() == EMPTY
    assert page.status_label.isHidden() is False
    assert page.table.isHidden() is True
    assert page.totals_label.isHidden() is True


def test_loading_text_while_the_read_is_pending(qtbot: QtBot) -> None:
    runner = DeferredRunner()
    page, vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()), runner=runner)
    assert vm.current.loading is True
    assert page.status_label.text() == LOADING
    runner.run_at(0)
    assert page.status_label.isHidden() is True
    assert page.table.model().rowCount() == 2


def test_the_list_is_read_only_when_first_shown(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows())
    page, _vm, _opener = _page(qtbot, source, show=False)
    assert source.list_queries == []
    page.show()
    assert len(source.list_queries) == 1
    page.hide()
    page.show()
    assert len(source.list_queries) == 1


# --- paging ----------------------------------------------------------------------------------


def test_paging_buttons_follow_the_page_and_move_it(qtbot: QtBot) -> None:
    page, vm, _opener = _page(qtbot, FakeInvoiceSource(_many(5)))
    assert page.page_label.text() == "Page 1 of 3"
    assert page.prev_button.isEnabled() is False
    assert page.next_button.isEnabled() is True
    page.next_button.click()
    assert vm.current.page == 1
    assert page.page_label.text() == "Page 2 of 3"
    assert page.prev_button.isEnabled() is True
    page.next_button.click()
    page.next_button.click()
    assert vm.current.page == 2
    assert page.next_button.isEnabled() is False
    page.prev_button.click()
    assert vm.current.page == 1
    assert page.count_label.text() == "5 invoices"


# --- selection and detail ----------------------------------------------------------------------


def test_selecting_a_row_loads_the_detail(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, vm, _opener = _page(qtbot, source)
    page.table.selectRow(0)
    assert source.shown == [1]
    assert page.detail.title.text().endswith("1/C26TAA/0000001 · issued 2026-03-15 · VND")
    assert "Seller Alpha" in page.detail.seller.text()
    assert "9900000001" in page.detail.seller.text()
    lines = page.detail.lines_table.model()
    assert lines.rowCount() == 1
    assert lines.data(lines.index(0, 1)) == "Paper"
    assert page.detail.rates_table.model().rowCount() == 1
    assert format_amount(Decimal("26395601"), "VND") in page.detail.flags.text()
    assert page.detail.pdf_note.text() == "Linked by file name"
    assert page.detail.open_pdf_button.isEnabled() is True
    assert vm.selected is not None and vm.selected.id == 1


def test_invoice_without_pdf_disables_open_pdf_and_says_so(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, _opener = _page(qtbot, source)
    page.table.selectRow(1)
    assert page.detail.open_pdf_button.isEnabled() is False
    assert page.detail.pdf_note.text() == "No PDF found"


def test_invoice_without_flags_says_no_problems_found(qtbot: QtBot) -> None:
    clean = replace(detail(3, with_pdf=False), stored=replace(detail(3).stored, flags=()))
    source = FakeInvoiceSource((summary(3),), details={3: clean})
    page, _vm, _opener = _page(qtbot, source)
    page.table.selectRow(0)
    assert page.detail.flags.text() == "No problems found"


def test_escape_clears_the_selection(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, vm, _opener = _page(qtbot, source)
    page.table.selectRow(0)
    qtbot.keyClick(page.table, Qt.Key.Key_Escape)
    assert vm.selected is None
    assert page.table.selectionModel().selectedRows() == []
    assert page.detail.open_xml_button.isEnabled() is False


def test_selection_survives_a_redraw_when_the_row_is_still_there(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, vm, _opener = _page(qtbot, source)
    page.table.selectRow(1)
    vm.refresh()
    assert [index.row() for index in page.table.selectionModel().selectedRows()] == [1]
    assert vm.selected is not None and vm.selected.id == 2


# --- actions: buttons, double click, context menu -------------------------------------------


def test_open_buttons_call_the_view_model(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, opener = _page(qtbot, source)
    page.table.selectRow(0)
    page.detail.open_pdf_button.click()
    page.detail.open_xml_button.click()
    page.detail.folder_button.click()
    assert opener.calls == [(PDF, 1, False), (XML, 1, False), (XML, 1, True)]


def test_double_click_opens_the_pdf(qtbot: QtBot) -> None:
    """The table reports a double click on a row; offscreen the mouse event is not delivered to
    the item view, so the signal the view emits for it is sent directly."""
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, opener = _page(qtbot, source)
    page.table.selectRow(0)  # the first click of a double click selects the row
    page.table.doubleClicked.emit(page.table.model().index(0, 2))
    assert opener.calls == [(PDF, 1, False)]


def test_double_click_on_another_row_than_the_loaded_one_opens_nothing(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, opener = _page(qtbot, source)
    page.table.selectRow(0)
    page.table.doubleClicked.emit(page.table.model().index(1, 2))
    assert opener.calls == []


def test_double_click_while_a_chosen_invoice_loads_opens_nothing_then_the_new_one_opens(
    qtbot: QtBot,
) -> None:
    """Invoice 1 is loaded, row 2 is chosen but its read has not ended: a double click on row 2
    must not open the PDF of invoice 1. When the read ends, it opens the PDF of invoice 2."""
    runner = DeferredRunner()
    source = FakeInvoiceSource(_rows(), details={1: detail(1), 2: detail(2)})
    page, _vm, opener = _page(qtbot, source, runner=runner)
    runner.run_at(0)  # the list
    page.table.selectRow(0)
    runner.run_at(0)  # invoice 1 loaded
    page.table.selectRow(1)  # invoice 2 chosen, not read yet
    page.table.doubleClicked.emit(page.table.model().index(1, 2))
    assert opener.calls == []
    runner.run_at(0)  # invoice 2 loaded
    page.table.doubleClicked.emit(page.table.model().index(1, 2))
    assert opener.calls == [(PDF, 1, False)]


def test_double_click_on_a_record_while_the_xml_invoice_is_loaded_opens_nothing(
    qtbot: QtBot,
) -> None:
    """XML 12 is loaded, record r12 (the same number) is chosen: the double click on r12 must not
    open the PDF of the XML invoice; once r12 is loaded it opens the record's file."""
    runner = DeferredRunner()
    source = FakeInvoiceSource(
        (summary(12),),
        details={12: detail(12)},
        records=(record(12),),
        record_details={12: record_detail(12)},
    )
    page, vm, opener = _page(qtbot, source, runner=runner)
    runner.run_at(0)  # the list with XML invoices only
    vm.set_filters(ALL)
    runner.run_at(0)  # the list with the record too
    page.table.selectRow(0)  # XML 12
    runner.run_at(0)
    page.table.selectRow(1)  # r12 chosen, not read yet
    page.table.doubleClicked.emit(page.table.model().index(1, 2))
    assert opener.calls == []
    runner.run_at(0)  # r12 loaded
    page.table.doubleClicked.emit(page.table.model().index(1, 2))
    assert opener.calls == [(path_of(12), 1, False)]


def test_context_menu_entries_follow_the_selection(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, opener = _page(qtbot, source)
    page.table.selectRow(1)  # no PDF
    page.table.context_requested.emit(QPoint(0, 0))
    menu = page.findChild(QMenu)
    assert menu is not None
    actions = menu.actions()
    assert [action.text() for action in actions] == ["Open PDF", "Open XML", "Show in folder"]
    assert [action.isEnabled() for action in actions] == [False, True, True]
    actions[1].trigger()
    assert opener.calls == [(XML, 1, False)]


# --- export ----------------------------------------------------------------------------------


def test_export_writes_the_file_and_shows_the_notice(
    qtbot: QtBot, invoice_service: InvoiceListService, tmp_path: Path
) -> None:
    target = tmp_path / "invoices.xlsx"
    page, vm, _opener = _page(qtbot, invoice_service, choose=lambda host: target)
    page.export_button.click()
    assert target.is_file()
    assert page.message_label.isHidden() is False
    assert page.message_label.text() == f"Exported {vm.current.total} invoices"


def test_cancelled_export_writes_nothing(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows())
    page, _vm, _opener = _page(qtbot, source, choose=lambda host: None)
    page.export_button.click()
    assert source.exports == []
    assert page.message_label.isHidden() is True


def test_existing_target_is_overwritten_only_when_the_dialog_gave_it(
    qtbot: QtBot, tmp_path: Path
) -> None:
    existing = tmp_path / "old.xlsx"
    existing.write_bytes(b"old")
    fresh = tmp_path / "new.xlsx"
    choice = [existing]
    source = FakeInvoiceSource(_rows())
    page, _vm, _opener = _page(qtbot, source, choose=lambda host: choice[0])
    page.export_button.click()
    assert source.exports[-1][1] == existing
    assert source.exports[-1][2] is True
    choice[0] = fresh
    page.export_button.click()
    assert source.exports[-1][1] == fresh
    assert source.exports[-1][2] is False


@pytest.mark.parametrize(
    ("error", "key"),
    [(TargetExistsError("x"), "error.export_exists"), (ExportError("x"), "error.export")],
)
def test_export_error_is_shown_as_its_message(
    qtbot: QtBot, tmp_path: Path, error: ExportError, key: str
) -> None:
    source = FakeInvoiceSource(_rows(), export_error=error)
    page, _vm, _opener = _page(qtbot, source, choose=lambda host: tmp_path / "a.xlsx")
    page.export_button.click()
    assert page.message_label.text() == english_catalog().t(key)


def test_the_next_action_clears_the_message(qtbot: QtBot, tmp_path: Path) -> None:
    source = FakeInvoiceSource(_rows())
    page, _vm, _opener = _page(qtbot, source, choose=lambda host: tmp_path / "a.xlsx")
    page.export_button.click()
    assert page.message_label.isHidden() is False
    page.filters._edits["seller"].setText("Alp")
    qtbot.keyClick(page.filters._edits["seller"], Qt.Key.Key_Return)
    assert page.message_label.isHidden() is True


# --- language --------------------------------------------------------------------------------


def test_switching_language_redraws_texts_and_keeps_selection_and_typed_text(
    qtbot: QtBot,
) -> None:
    catalog = english_catalog()
    source = FakeInvoiceSource(_rows(), details=_details())
    page, _vm, _opener = _page(qtbot, source, catalog=catalog)
    page.table.selectRow(0)
    edit = page.filters._edits["seller"]
    qtbot.keyClicks(edit, "Alp")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    catalog.set_language("vi")
    try:
        assert page.export_button.text() == catalog.t("invoices.export")
        assert page.export_button.text() != "Export to Excel…"
        header = page.table.model().headerData(DATE_COLUMN, Qt.Orientation.Horizontal)
        assert header == catalog.t("invoices.col_date")
        assert edit.text() == "Alp"
        assert [index.row() for index in page.table.selectionModel().selectedRows()] == [0]
    finally:
        catalog.set_language("en")


# --- width and keyboard ----------------------------------------------------------------------


def test_the_page_fits_1280_pixels_with_a_selection(qtbot: QtBot) -> None:
    totals = (_totals("VND"), _totals("USD"))
    source = FakeInvoiceSource(_rows(), details=_details(), totals=totals)
    page, _vm, _opener = _page(qtbot, source)
    page.table.selectRow(0)
    page.resize(MAX_WIDTH_PX, 720)
    assert page.minimumSizeHint().width() <= MAX_WIDTH_PX


def test_keyboard_order_goes_filters_then_list_then_paging_then_detail(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    order = _focus_order(page.filters.focus_chain()[0])
    assert order.index(page.export_button) < order.index(page.table)
    assert order.index(page.table) < order.index(page.prev_button)
    assert order.index(page.next_button) < order.index(page.detail.open_pdf_button)
    assert order.index(page.detail.open_pdf_button) < order.index(page.detail.folder_button)


def test_accessible_names_and_tooltips_are_set(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    assert page.table.accessibleName() == "Invoice list"
    assert page.detail.accessibleName() == "Invoice details"
    assert page.export_button.accessibleName() == "Export the invoices to Excel"
    tip = "Save the invoices that match the filters to an Excel file"
    assert page.export_button.toolTip() == tip


def test_a_flagged_badge_is_drawn_in_the_theme_danger_colour(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows()))
    model = page.table.model()
    flagged = model.data(model.index(0, FLAGS_COLUMN), Qt.ItemDataRole.ForegroundRole)
    assert isinstance(flagged, QBrush)
    assert flagged.color().name() == TOKENS.danger.lower()
    assert model.data(model.index(1, FLAGS_COLUMN), Qt.ItemDataRole.ForegroundRole) is None


def test_no_label_shows_a_raw_catalog_key(qtbot: QtBot) -> None:
    page, _vm, _opener = _page(qtbot, FakeInvoiceSource(_rows(), details=_details()))
    page.table.selectRow(0)
    texts = [label.text() for label in page.findChildren(QLabel)]
    assert not [text for text in texts if text.startswith("invoices.")]


# --- main window ------------------------------------------------------------------------------


def _window(
    qtbot: QtBot,
    source: FakeInvoiceSource,
    *,
    passage: PassageViewModel | None = None,
    page_size: int = PAGE_SIZE,
    contracts: ContractsViewModel | None = None,
    vietnamese: bool = False,
) -> tuple[MainWindow, InvoicesViewModel]:
    text = english_catalog()
    if vietnamese:
        text.set_language("vi")
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
    )

    def no_launch(args: object) -> None:
        raise AssertionError(f"the invoices tab must not start the indexer: {args!r}")

    indexer = IndexerProcess(
        launcher=no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    vm = InvoicesViewModel(
        source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=page_size
    )
    window = MainWindow(
        search, shell, text, invoices=vm, invoice_passage=passage, contracts=contracts
    )
    qtbot.addWidget(window)
    window.show()
    return window, vm


def test_the_window_has_the_invoices_tab_with_its_title(qtbot: QtBot) -> None:
    window, _vm = _window(qtbot, FakeInvoiceSource(_rows()))
    assert TAB_INVOICES in window.top_bar.tab_ids()
    assert window.top_bar.tab_button(TAB_INVOICES).text() == "Invoices"


def test_the_list_is_read_only_when_the_tab_is_first_shown(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows())
    window, _vm = _window(qtbot, source)
    assert source.list_queries == []
    window.show_tab(TAB_INVOICES)
    assert len(source.list_queries) == 1
    window.show_tab("search")
    window.show_tab(TAB_INVOICES)
    assert len(source.list_queries) == 1


def test_closing_the_window_stops_the_page_and_the_panel_from_redrawing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(InvoicesPage, "redraw", lambda self: calls.append(1))
    monkeypatch.setattr(InvoiceFilterPanel, "redraw", lambda self: calls.append(2))
    source = FakeInvoiceSource(_rows())
    window, vm = _window(qtbot, source)
    window.show_tab(TAB_INVOICES)
    window.close()
    calls.clear()
    vm.reset_filters()
    assert calls == []
    assert window._invoices_page is not None


def test_reset_button_clears_the_typed_filters(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(_rows())
    page, vm, _opener = _page(qtbot, source)
    edit = page.filters._edits["seller"]
    qtbot.keyClicks(edit, "Alp")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert vm.filters.seller == "Alp"
    _button(page, "Reset").click()
    assert vm.filters == InvoiceFilterState()
    assert edit.text() == ""
