"""Grabbing the window and its parts to PNG, and waiting for the results and the preview (M14-T20).

The functions here drive a window that is already built: a tab, the invoice detail, the Overview
scrolled down, the log window, a selected result with its preview, and the Advanced panel. Nothing
is shown on the screen. A grab that is one colour is reported as blank, never saved silently.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QScrollArea, QToolButton, QWidget
from shot_base import (
    ADVANCED_SCREEN,
    CONTRACT_CORRECTION_SCREEN,
    CONTRACT_DETAIL_SCREEN,
    CONTRACTS_SCREEN,
    EINVOICE_FOLDER,
    HISTORY_SCREEN,
    INVOICE_DETAIL_SCREEN,
    LOG_WINDOW_SCREEN,
    OVERVIEW_LOWER_SCREEN,
    ROW_WAIT_S,
    SETTLE_MS,
    TICK_S,
    TIMER_WAIT_S,
    PreviewShot,
    ShotSet,
)

from docsearch.common.errors import DocSearchError
from docsearch.gui.container import GuiContainer
from docsearch.gui.object_names import CONTRACT_FIELDS, HISTORY_BUTTON
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.contract_table import TO_CHECK_COLUMN
from docsearch.gui.views.contracts_page import ContractsPage
from docsearch.gui.views.documents_page import SHOW_CONTRACTS, DocumentsPage
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.invoice_table import FLAGS_COLUMN, InvoiceTableView
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import TAB_INVOICES, TAB_OVERVIEW, TAB_SEARCH, MainWindow
from docsearch.gui.views.overview_page import OverviewPage
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.search.query import MatchType


def is_blank(image: QImage) -> bool:
    """True when every pixel of ``image`` has the same colour (or the image is empty)."""
    if image.isNull() or image.width() == 0 or image.height() == 0:
        return True
    argb = image.convertToFormat(QImage.Format.Format_ARGB32)
    width, height = argb.width(), argb.height()
    row_bytes = width * 4
    per_line = argb.bytesPerLine()
    data = bytes(argb.constBits())
    first_row = data[:row_bytes]
    first_pixel = first_row[:4]
    if first_row != first_pixel * width:
        return False
    return all(data[y * per_line : y * per_line + row_bytes] == first_row for y in range(height))


def settle(app: QApplication) -> None:
    """Let the thread pool finish, then pump events for the window's timers (status poll)."""
    QThreadPool.globalInstance().waitForDone(SETTLE_MS)
    deadline = time.monotonic() + TIMER_WAIT_S
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(TICK_S)
    app.processEvents()


def _prepare(widget: QWidget, size: tuple[int, int] | None = None) -> None:
    """Keep the widget off the screen; give it a size when one is wanted."""
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    if size is not None:
        widget.resize(*size)


def _save_grab(app: QApplication, widget: QWidget, out: Path, name: str) -> bool:
    """Grab ``widget`` to ``out/name``; print ``OK`` or ``BLANK``. True when it is not blank."""
    settle(app)
    image = widget.grab().toImage()
    if is_blank(image):
        print(f"BLANK {name}")
        return False
    # Qt picks the PNG format from the file suffix.
    if not image.save(str(out / name)):
        print(f"SAVE-FAILED {name}")
        return False
    print(f"OK {name} {image.width()}x{image.height()}")
    return True


def _capture_tab(app: QApplication, window: MainWindow, shots: ShotSet, tab: str) -> bool:
    """Show one tab of the main window and grab it as ``<lang>-<tab>.png``."""
    window.show_tab(tab)
    app.processEvents()
    return _save_grab(app, window, shots.out, shots.name(tab))


def _capture_invoice_detail(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Invoices tab with its first flagged invoice selected, as ``<lang>-invoices-detail.png``.

    The row is chosen from the list's own model (its flag column shows the badge); the selection
    goes through the view, so the detail loads the way it does for a user.
    """
    name = shots.name(INVOICE_DETAIL_SCREEN)
    window.show_tab(TAB_INVOICES)
    settle(app)
    page = window.findChild(InvoicesPage)
    if page is None:
        raise DocSearchError("the window has no invoices page")
    view = page.findChild(InvoiceTableView)
    if view is None:
        raise DocSearchError("the invoices page has no list")
    model = view.model()
    for row in range(model.rowCount()):
        if model.data(model.index(row, FLAGS_COLUMN)):
            view.selectRow(row)
            return _save_grab(app, window, shots.out, name)
    print(f"NO-RESULT {name}")
    return False


def _contracts_page(window: MainWindow) -> ContractsPage:
    """The Contracts list, chosen with the switch of the Invoices tab; raises without one."""
    documents = window.findChild(DocumentsPage)
    if documents is None or documents.contracts is None:
        raise DocSearchError("the window has no contracts page")
    window.show_tab(TAB_INVOICES)
    documents.show_list(SHOW_CONTRACTS)
    return documents.contracts


def _capture_contracts(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Contracts list from the switch, as ``<lang>-contracts.png``."""
    name = shots.name(CONTRACTS_SCREEN)
    _contracts_page(window)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_contract_detail(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """A contract just selected, header in view, no field chosen: ``<lang>-contracts-detail``.

    The row comes from the list's own model (its "To check" column) and the selection goes
    through the table, so the detail loads the way it does for a user.
    """
    name = shots.name(CONTRACT_DETAIL_SCREEN)
    page = _contracts_page(window)
    settle(app)
    row = _row_to_check(page)
    if row is None:
        print(f"NO-RESULT {name}")
        return False
    page.table.selectRow(row)
    settle(app)
    _detail_scroll(page).verticalScrollBar().setValue(0)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_contract_correction(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The lowest field chosen by a click, correction open: ``<lang>-contracts-correction``.

    The field is chosen with the mouse and the line is opened with the E key on the field list,
    as a user would do it.
    """
    name = shots.name(CONTRACT_CORRECTION_SCREEN)
    page = _contracts_page(window)
    settle(app)
    row = _row_to_check(page)
    if row is None:
        print(f"NO-RESULT {name}")
        return False
    page.table.selectRow(row)
    settle(app)
    rows = page.detail.field_rows()
    if not rows:
        print(f"NO-RESULT {name}")
        return False
    lowest = rows[-1]
    QTest.mouseClick(lowest, Qt.MouseButton.LeftButton)
    settle(app)
    field_list = page.detail.findChild(QWidget, CONTRACT_FIELDS)
    if field_list is None:
        raise DocSearchError("the contract detail has no field list")
    QTest.keyClick(field_list, Qt.Key.Key_E)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _detail_scroll(page: ContractsPage) -> QScrollArea:
    """The scroll area above the answer bar of the contract detail."""
    scroll = page.detail.findChild(QScrollArea)
    if scroll is None:
        raise DocSearchError("the contract detail has no scroll area")
    return scroll


def _row_to_check(page: ContractsPage) -> int | None:
    """The first row of the list whose "To check" column is not empty."""
    model = page.table.model()
    for row in range(model.rowCount()):
        if model.data(model.index(row, TO_CHECK_COLUMN)):
            return row
    return None


def _capture_overview_lower(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Overview scrolled to its last cards: ``<lang>-overview-lower.png`` (M14-T15)."""
    window.show_tab(TAB_OVERVIEW)
    page = window.findChild(OverviewPage)
    if page is None:
        raise DocSearchError("the window has no overview page")
    page.scroll_to_end()
    return _save_grab(app, window, shots.out, shots.name(OVERVIEW_LOWER_SCREEN))


def _capture_log_window(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The log window, opened from the Overview's history card: ``<lang>-log-window.png``."""
    window.show_tab(TAB_OVERVIEW)
    card = window.findChild(HistoryCard)
    if card is None:
        raise DocSearchError("the overview has no history card")
    card.open_log()
    log_window = card.log_window()
    if log_window is None:
        raise DocSearchError("the history card did not open the log window")
    saved = _save_grab(app, log_window, shots.out, shots.name(LOG_WINDOW_SCREEN))
    log_window.close()
    return saved


def _capture_preview(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet, case: PreviewShot
) -> bool:
    """Search, select the first result of the wanted kind, wait for its preview, grab the window.

    The selection is the list's own current row, which is what a click or the arrow keys set;
    the preview view model then loads the unit as it does for a user.
    """
    name = shots.name(case.screen)
    gui.search.set_query(case.query)
    gui.search.run()
    settle(app)
    window.show_tab(TAB_SEARCH)
    view = _result_view(window)
    row = _wait_for_row(app, view, case.suffix, ROW_WAIT_S)
    if row is None:
        print(f"NO-RESULT {name}")
        return False
    view.setCurrentIndex(_result_model(view).index(row, 0))
    reason = _wait_for_preview(app, gui.preview, case.wait_s)
    if reason is not None:
        print(f"PREVIEW-FAILED {name} {reason}")
        return False
    return _save_grab(app, window, shots.out, name)


def _capture_advanced(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet, query: str
) -> bool:
    """The search tab with the Advanced panel open and one option set ("any word"), so the badge
    and the "Filtered: ..." line show; grabbed as ``<lang>-search-advanced.png`` (M11-T14)."""
    gui.search.set_query(query)
    gui.search.set_match(MatchType.ANY)
    gui.search.run()
    settle(app)
    window.show_tab(TAB_SEARCH)
    window.search_page.filters.set_advanced_open(True)
    app.processEvents()
    return _save_grab(app, window, shots.out, shots.name(ADVANCED_SCREEN))


def _capture_history(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The ▾ history menu of the search tab, open, grabbed as ``<lang>-search-history.png``
    (M14-T26): the recent searches first, then the saved ones."""
    window.show_tab(TAB_SEARCH)
    app.processEvents()
    menu = _history_menu(window)
    menu.aboutToShow.emit()
    menu.adjustSize()
    app.processEvents()
    return _save_grab(app, menu, shots.out, shots.name(HISTORY_SCREEN))


def _history_menu(window: MainWindow) -> QMenu:
    """The menu of the search page's ▾ button."""
    button = window.search_page.findChild(QToolButton, HISTORY_BUTTON)
    menu = None if button is None else button.menu()
    if not isinstance(menu, QMenu):
        raise DocSearchError("the search page has no history menu")
    return menu


def _result_view(window: MainWindow) -> ResultListView:
    """The result list of the search page of ``window``."""
    view = window.search_page.findChild(ResultListView)
    if view is None:
        raise DocSearchError("the search page has no result list")
    return view


def _result_model(view: ResultListView) -> ResultListModel:
    """The model behind the result list (the view's own model, not a copy)."""
    model = view.model()
    if not isinstance(model, ResultListModel):
        raise DocSearchError("the result list has no result model")
    return model


def _wait_for_row(
    app: QApplication, view: ResultListView, suffix: str, timeout_s: float
) -> int | None:
    """Row of the first result whose file ends with ``suffix``, or None.

    Files of the e-invoice folder are passed over: their fictional tax codes have a correct check
    digit, and a public picture must not show one.

    Rows are read in order; a row whose page is still loading stops the scan, the events are
    pumped and the scan starts again, until the bound. Returns None when no such row exists.
    """
    model = _result_model(view)
    deadline = time.monotonic() + timeout_s
    while True:
        pending = False
        for row in range(model.rowCount()):
            hit = model.hit_at(row)
            if hit is None:
                pending = True
                break
            if _may_preview(hit.file_path, suffix):
                return row
        if not pending or time.monotonic() >= deadline:
            return None
        app.processEvents()
        time.sleep(TICK_S)


def _may_preview(path: Path, suffix: str) -> bool:
    """True for a file of the wanted kind that is not one of the generated e-invoices."""
    return path.suffix.lower() == suffix and EINVOICE_FOLDER not in path.parts


def _wait_for_preview(app: QApplication, preview: PreviewViewModel, timeout_s: float) -> str | None:
    """Pump events until the preview is no longer busy or preparing.

    Returns None when a unit is shown, else the reason (``timeout after N s`` or the catalog key
    of the error). The text is never a document text.
    """
    deadline = time.monotonic() + timeout_s
    while preview.busy or preview.preparing:
        if time.monotonic() >= deadline:
            return f"timeout after {timeout_s:g} s"
        app.processEvents()
        time.sleep(TICK_S)
    app.processEvents()
    if preview.current is None:
        return preview.error or "no preview"
    return None
