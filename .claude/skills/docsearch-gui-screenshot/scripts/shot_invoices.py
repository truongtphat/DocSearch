"""The PDF invoice pictures (M15-T36): the mixed list of XML, PDF and scan invoices, a PDF invoice
selected with no field chosen, the same with a field to check chosen, and the correction line
opened with E.

Each capture drives the window the way a user does: the Invoices tab, a row of the list, a click on
a field, the E key. No text of the documents is printed; a picture that cannot be taken prints
``NO-RESULT`` and its name.
"""

from __future__ import annotations

from collections.abc import Iterator

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from shot_base import (
    INVOICE_LIST_SCREEN,
    INVOICE_RECORD_CORRECTION_SCREEN,
    INVOICE_RECORD_OPEN_SCREEN,
    INVOICE_RECORD_SCREEN,
    ShotSet,
)
from shot_capture import _save_grab, settle
from shot_contracts import pick_index

from docsearch.common.errors import DocSearchError
from docsearch.gui.object_names import INVOICE_RECORD_FIELDS
from docsearch.gui.views.documents_page import SHOW_INVOICES, DocumentsPage
from docsearch.gui.views.invoice_table import TO_CHECK_COLUMN, InvoiceTableView
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import TAB_INVOICES, MainWindow


def _invoices_page(window: MainWindow) -> InvoicesPage:
    """The Invoices list, chosen with the switch of the Invoices tab; raises without one."""
    documents = window.findChild(DocumentsPage)
    if documents is None:
        raise DocSearchError("the window has no documents page")
    window.show_tab(TAB_INVOICES)
    documents.show_list(SHOW_INVOICES)
    page = window.findChild(InvoicesPage)
    if page is None:
        raise DocSearchError("the window has no invoices page")
    return page


def _rows_to_check(page: InvoicesPage) -> Iterator[int]:
    """The rows of the list whose "To check" column is not empty, in list order."""
    view = page.findChild(InvoiceTableView)
    if view is None:
        raise DocSearchError("the invoices page has no list")
    model = view.model()
    for row in range(model.rowCount()):
        if model.data(model.index(row, TO_CHECK_COLUMN)):
            yield row


def _select_checked_record(app: QApplication, page: InvoicesPage) -> int | None:
    """Select the first row to check that opens a PDF or scan record with a field to check.

    Returns the position of that field in the record; None when no row qualifies.
    """
    view = page.findChild(InvoiceTableView)
    if view is None:
        raise DocSearchError("the invoices page has no list")
    for row in _rows_to_check(page):
        view.selectRow(row)
        settle(app)
        if not page.detail_area.shows_record:
            continue
        index = pick_index([field_row.field.state_key for field_row in page.record.field_rows()])
        if index is not None:
            return index
    return None


def _open_checked_record(app: QApplication, page: InvoicesPage) -> bool:
    """Select the record of :func:`_select_checked_record` and choose its field by a click."""
    index = _select_checked_record(app, page)
    if index is None:
        return False
    QTest.mouseClick(page.record.field_rows()[index], Qt.MouseButton.LeftButton)
    settle(app)
    return True


def _capture_invoice_list(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The list of XML, PDF and scan invoices, as ``<lang>-invoices-mixed.png``."""
    name = shots.name(INVOICE_LIST_SCREEN)
    _invoices_page(window)
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_invoice_record_open(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """A PDF invoice selected, no field chosen: ``<lang>-invoices-record-open``."""
    name = shots.name(INVOICE_RECORD_OPEN_SCREEN)
    page = _invoices_page(window)
    settle(app)
    if _select_checked_record(app, page) is None:
        print(f"NO-RESULT {name}")
        return False
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_invoice_record(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """A PDF invoice with a field to check chosen, its page beside: ``<lang>-invoices-record``."""
    name = shots.name(INVOICE_RECORD_SCREEN)
    page = _invoices_page(window)
    settle(app)
    if not _open_checked_record(app, page):
        print(f"NO-RESULT {name}")
        return False
    settle(app)
    return _save_grab(app, window, shots.out, name)


def _capture_invoice_pictures(app: QApplication, window: MainWindow, shots: ShotSet) -> list[bool]:
    """The four invoice pictures in the order of the run: the list, the record open, the record
    with a field chosen, the correction."""
    return [
        _capture_invoice_list(app, window, shots),
        _capture_invoice_record_open(app, window, shots),
        _capture_invoice_record(app, window, shots),
        _capture_invoice_correction(app, window, shots),
    ]


def _capture_invoice_correction(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The same field with the correction line open: ``<lang>-invoices-record-correction``.

    The line is opened with the E key on the field list, as a user would do it.
    """
    name = shots.name(INVOICE_RECORD_CORRECTION_SCREEN)
    page = _invoices_page(window)
    settle(app)
    if not _open_checked_record(app, page):
        print(f"NO-RESULT {name}")
        return False
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    if field_list is None:
        raise DocSearchError("the invoice record has no field list")
    QTest.keyClick(field_list, Qt.Key.Key_E)
    settle(app)
    return _save_grab(app, window, shots.out, name)
