"""The export button of the invoice filter row (M15-T36, fix round 1): when the row fits on one
line, the export button sits at the right edge of the row, as on the Contracts screen."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.object_names import INVOICE_EXPORT
from docsearch.gui.views.invoice_filter_panel import InvoiceFilterPanel
from docsearch.gui.views.main_window import TAB_INVOICES
from tests.gui.test_invoices_page import _window
from tests.gui.test_invoices_vm import FakeInvoiceSource, summary

pytestmark = pytest.mark.gui

WIDE_WIDTH = 2400  # the whole row needs about 1,930 pixels on one line
HEIGHT = 900


def test_the_export_button_is_at_the_right_edge_of_a_filter_row_that_fits(qtbot: QtBot) -> None:
    window, _vm = _window(qtbot, FakeInvoiceSource((summary(1), summary(2))))
    window.resize(WIDE_WIDTH, HEIGHT)
    window.show()
    qtbot.waitExposed(window)
    window.show_tab(TAB_INVOICES)
    for _ in range(2):
        QApplication.processEvents()
    panel = window.findChild(InvoiceFilterPanel)
    export = window.findChild(QWidget, INVOICE_EXPORT)
    assert panel is not None
    assert export is not None
    right_of_export = export.mapTo(panel, export.rect().topRight()).x()
    assert right_of_export == panel.contentsRect().right()
