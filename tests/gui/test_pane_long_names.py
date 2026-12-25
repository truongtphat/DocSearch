"""The detail panes with a long file name that has no space (M15-T36, fix round 1): the content of a
contract and of a PDF invoice record is never wider than the pane, and choosing a field never moves
the pane sideways. Fictional names only."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QScrollArea
from pytestqt.qtbot import QtBot

from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.contract_detail import ContractDetailPane
from docsearch.gui.views.invoices_page import InvoicesPage
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers as ContractAnswers
from tests.gui.test_contracts_vm import FakeContractSource, detail_of
from tests.gui.test_contracts_vm import FakeOpener as ContractOpener
from tests.gui.test_invoice_record_pane import _page
from tests.gui.test_invoice_records_vm import record, record_detail, record_ref, source_with
from tests.gui.test_invoices_vm import FakeInvoiceSource

pytestmark = pytest.mark.gui

# One word without a space, far wider than a pane of 420 pixels.
LONG_NAME = "Hop-dong-mua-ban-" + "x" * 160 + ".pdf"
PANE_WIDTH = 420
PANE_HEIGHT = 640


def _settle() -> None:
    for _ in range(2):
        QApplication.processEvents()


def _assert_fits_and_still(scroll: QScrollArea) -> None:
    """The content is no wider than the visible part, and the horizontal position is 0."""
    assert scroll.widget().width() <= scroll.viewport().width()
    assert scroll.horizontalScrollBar().value() == 0


def test_a_contract_with_a_long_name_fits_its_pane_and_does_not_scroll_sideways(
    qtbot: QtBot,
) -> None:
    text = english_catalog()
    contract = detail_of(1, checks=1, copies=(2,))
    long_row = replace(contract.row, path=Path("Contracts") / LONG_NAME)
    contract = replace(contract, row=long_row)
    source = FakeContractSource((contract,))
    vm = ContractsViewModel(source, ContractAnswers(), ContractOpener(), text, runner=sync_runner)
    pane = ContractDetailPane(vm, text)
    qtbot.addWidget(pane)
    pane.resize(PANE_WIDTH, PANE_HEIGHT)
    pane.show()
    vm.select(1)
    pane.redraw()
    _settle()
    scroll = pane.findChild(QScrollArea)
    assert scroll is not None
    _assert_fits_and_still(scroll)
    qtbot.mouseClick(pane._list.rows()[-1], Qt.MouseButton.LeftButton)
    _settle()
    _assert_fits_and_still(scroll)


def test_a_record_with_a_long_name_fits_its_pane_and_does_not_scroll_sideways(
    qtbot: QtBot,
) -> None:
    detail = replace(record_detail(31, checks=1), path=Path("Invoices") / LONG_NAME)
    source: FakeInvoiceSource = source_with(
        rows=(record(31, checks=1, copies=1),), details={31: detail}
    )
    page, vm, _answers, _opener = _page(qtbot, source)
    page.resize(PANE_WIDTH + 120, PANE_HEIGHT)
    _settle()
    vm.select(record_ref(31))
    _settle()
    assert isinstance(page, InvoicesPage)
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    _assert_fits_and_still(scroll)
    qtbot.mouseClick(page.record.field_rows()[-1], Qt.MouseButton.LeftButton)
    _settle()
    _assert_fits_and_still(scroll)
