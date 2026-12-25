"""The filters of the Invoices tab for the sources and the amounts to check (M15-T36), offscreen:
the check box "Only invoices to check" beside the problems box, the three source boxes in the
folded panel, the refusal of no source (the box stays unticked), Reset, and the keys of the boxes.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox
from pytestqt.qtbot import QtBot

from docsearch.domain.invoice_list import InvoiceSource
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_NEEDS_CHECKING,
    INVOICE_PROBLEMS_ONLY,
    INVOICE_SOURCE_PDF,
    INVOICE_SOURCE_SCAN,
    INVOICE_SOURCE_XML,
)
from docsearch.gui.viewmodels.invoice_filters import ALL_SOURCES
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.invoice_filter_panel import InvoiceFilterPanel
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers
from tests.gui.test_invoices_vm import FakeInvoiceSource, FakeOpener, detail, summary

pytestmark = pytest.mark.gui

ALL = frozenset(InvoiceSource)
BOXES = {
    InvoiceSource.XML: INVOICE_SOURCE_XML,
    InvoiceSource.PDF: INVOICE_SOURCE_PDF,
    InvoiceSource.SCAN: INVOICE_SOURCE_SCAN,
}


def _panel(
    qtbot: QtBot, catalog: Catalog | None = None
) -> tuple[InvoiceFilterPanel, InvoicesViewModel]:
    text = english_catalog() if catalog is None else catalog
    source = FakeInvoiceSource((summary(12),), details={12: detail(12)})
    vm = InvoicesViewModel(
        source, FakeAnswers(), FakeOpener(), text, runner=sync_runner, page_size=10
    )
    panel = InvoiceFilterPanel(vm, text)
    qtbot.addWidget(panel)
    panel.show()
    panel._more.click()
    vm.refresh()
    return panel, vm


def _box(panel: InvoiceFilterPanel, source: InvoiceSource) -> QCheckBox:
    box = panel.findChild(QCheckBox, BOXES[source])
    assert box is not None
    return box


def test_the_to_check_box_sits_beside_the_problems_box_in_the_row(qtbot: QtBot) -> None:
    panel, _vm = _panel(qtbot)
    problems = panel.findChild(QCheckBox, INVOICE_PROBLEMS_ONLY)
    to_check = panel.findChild(QCheckBox, INVOICE_NEEDS_CHECKING)
    assert problems is not None and to_check is not None
    assert to_check.text() == "Only invoices to check"
    chain = panel.focus_chain()
    assert chain.index(problems) + 1 == chain.index(to_check)


def test_ticking_the_to_check_box_lists_only_the_invoices_to_check(qtbot: QtBot) -> None:
    panel, vm = _panel(qtbot)
    to_check = panel.findChild(QCheckBox, INVOICE_NEEDS_CHECKING)
    assert to_check is not None
    to_check.click()
    assert vm.filters.needs_checking is True
    to_check.click()
    assert vm.filters.needs_checking is False


def test_all_three_sources_are_ticked_and_labelled_by_default(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel, vm = _panel(qtbot, catalog)
    assert vm.filters.sources == ALL_SOURCES == ALL
    assert panel.findChild(QCheckBox, INVOICE_SOURCE_XML).text() == "XML"
    assert panel.findChild(QCheckBox, INVOICE_SOURCE_PDF).text() == "PDF"
    assert panel.findChild(QCheckBox, INVOICE_SOURCE_SCAN).text() == "Scan"
    assert all(_box(panel, source).isChecked() for source in ALL)


def test_unticking_a_source_lists_the_other_two(qtbot: QtBot) -> None:
    panel, vm = _panel(qtbot)
    _box(panel, InvoiceSource.PDF).click()
    assert vm.filters.sources == frozenset({InvoiceSource.XML, InvoiceSource.SCAN})
    assert not _box(panel, InvoiceSource.PDF).isChecked()
    assert _box(panel, InvoiceSource.SCAN).isChecked()


def test_a_source_box_is_ticked_by_the_space_key(qtbot: QtBot) -> None:
    panel, vm = _panel(qtbot)
    qtbot.keyClick(_box(panel, InvoiceSource.SCAN), Qt.Key.Key_Space)
    assert vm.filters.sources == frozenset({InvoiceSource.XML, InvoiceSource.PDF})


def test_unticking_the_last_source_is_refused_and_its_box_stays_unticked(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel, vm = _panel(qtbot, catalog)
    for source in ALL:
        _box(panel, source).click()
    assert vm.filter_error == "invoices.error_sources"
    assert panel._error.text() == catalog.t("invoices.error_sources")
    assert not panel._error.isHidden()
    assert not _box(panel, InvoiceSource.SCAN).isChecked()


def test_reset_ticks_all_three_sources_again(qtbot: QtBot) -> None:
    panel, vm = _panel(qtbot)
    for source in ALL:
        _box(panel, source).click()
    assert vm.filter_error is not None
    panel._reset.click()
    assert vm.filter_error is None
    assert vm.filters.sources == ALL
    assert all(_box(panel, source).isChecked() for source in ALL)


def test_the_sources_follow_a_language_change(qtbot: QtBot) -> None:
    catalog = english_catalog()
    panel, _vm = _panel(qtbot, catalog)
    catalog.set_language("vi")
    try:
        assert _box(panel, InvoiceSource.SCAN).text() == catalog.t("invoices.source_scan")
        assert panel.findChild(QCheckBox, INVOICE_NEEDS_CHECKING).text() == catalog.t(
            "invoices.label_needs_checking"
        )
    finally:
        catalog.set_language("en")
