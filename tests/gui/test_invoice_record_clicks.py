"""The PDF invoice record by mouse and keys, and the texts in Vietnamese (M15-T36, fix round 1):
Correct by mouse and its save, Undo by its button and by U on an answered field, Up and Down, two
saved answers in a row through real clicks, the exact Vietnamese texts, and object names unique in
one window with both screens and both page panes built. Fictional rows only."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.document_fields import FieldAnswer, FieldState
from docsearch.domain.invoice_list import InvoiceSource
from docsearch.domain.invoice_record import parse_ref
from docsearch.gui import object_names
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_RECORD_CONFIRM,
    INVOICE_RECORD_CORRECT,
    INVOICE_RECORD_FIELDS,
    INVOICE_RECORD_UNDO,
)
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.invoice_views import TotalsRow, row_of
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.invoice_source_boxes import SourceBoxes
from docsearch.gui.views.invoice_table import TOTAL_COLUMN, InvoiceListModel, totals_text
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.table_marks import UNSETTLED_MARK
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_page import FakeLayout, FakePassageService
from tests.gui.test_contracts_vm import FakeAnswers as ContractAnswers
from tests.gui.test_contracts_vm import FakeContractSource
from tests.gui.test_contracts_vm import FakeOpener as ContractOpener
from tests.gui.test_invoice_record_pane import (
    CHECKED_RECORD,
    COPY_OF_RECORD,
    KEY,
    NOTICE_SAVED,
    _button,
    _choose,
    _page,
    _source,
)
from tests.gui.test_invoice_records_vm import record, record_detail, record_ref, source_with
from tests.gui.test_invoices_page import _window
from tests.gui.test_invoices_vm import FakeInvoiceSource

pytestmark = pytest.mark.gui

ANSWERED_AT = datetime(2026, 3, 4, 9, 0, tzinfo=UTC)
SECOND_FIELD: tuple[str, int] = ("seller_name", 0)


def _answered_source() -> FakeInvoiceSource:
    """A record whose total is already confirmed, so its Undo is on."""
    detail = record_detail(CHECKED_RECORD, checks=1, copies=(COPY_OF_RECORD,))
    stored = detail.stored
    fields = tuple(
        replace(field, answer=FieldAnswer(FieldState.CONFIRMED, ANSWERED_AT))
        if field.read.key == KEY
        else field
        for field in stored.record.fields
    )
    answered = replace(detail, stored=replace(stored, record=replace(stored.record, fields=fields)))
    return source_with(
        rows=(record(CHECKED_RECORD, checks=1, copies=1),), details={CHECKED_RECORD: answered}
    )


def _field_list(page: InvoicesPage) -> QWidget:
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    return field_list


def _click_row(qtbot: QtBot, page: InvoicesPage, wanted: object) -> None:
    """A real click on the list row whose reference is ``wanted``, in its first cell."""
    model = page.table.model()
    for row in range(model.rowCount()):
        if parse_ref(page._model.row_at(row).row_ref) == wanted:
            rect = page.table.visualRect(model.index(row, 0))
            qtbot.mouseClick(page.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
            return
    raise AssertionError(f"no row {wanted!r}")


def _other_row_ref(page: InvoicesPage) -> object:
    """The reference of a list row that is not the record of these tests."""
    for row in range(page.table.model().rowCount()):
        ref = parse_ref(page._model.row_at(row).row_ref)
        if ref != record_ref(CHECKED_RECORD):
            return ref
    raise AssertionError("the list has no other row")


def test_correct_by_mouse_opens_the_line_and_enter_saves_the_value(qtbot: QtBot) -> None:
    page, vm, fake, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CORRECT), Qt.MouseButton.LeftButton)
    assert page.record._answers.is_correcting()
    edit = page.record._answers._correction
    assert isinstance(edit, QLineEdit)
    edit.selectAll()
    qtbot.keyClicks(edit, "1200")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert fake.calls[-1][0] == "correct"
    assert fake.calls[-1][2] == KEY
    assert fake.calls[-1][4] == "1200"


def test_undo_by_its_button_answers_undo_for_the_chosen_field(qtbot: QtBot) -> None:
    page, vm, fake, _opener = _page(qtbot, _answered_source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    undo = _button(page, INVOICE_RECORD_UNDO)
    assert undo.isEnabled()
    qtbot.mouseClick(undo, Qt.MouseButton.LeftButton)
    assert fake.calls[-1][0] == "undo"
    assert fake.calls[-1][2] == KEY


def test_u_on_an_answered_field_answers_undo(qtbot: QtBot) -> None:
    page, vm, fake, _opener = _page(qtbot, _answered_source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    qtbot.keyClick(_field_list(page), Qt.Key.Key_U)
    assert fake.calls[-1][0] == "undo"
    assert fake.calls[-1][2] == KEY


def test_up_and_down_move_the_chosen_field(qtbot: QtBot) -> None:
    page, vm, _fake, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    rows = page.record.field_rows()
    first, second = rows[0].field.key, rows[1].field.key
    qtbot.mouseClick(rows[0], Qt.MouseButton.LeftButton)
    assert page.record.chosen_field() == first
    qtbot.keyClick(_field_list(page), Qt.Key.Key_Down)
    assert page.record.chosen_field() == second
    qtbot.keyClick(_field_list(page), Qt.Key.Key_Up)
    assert page.record.chosen_field() == first


def test_two_saved_answers_in_a_row_each_show_their_notice(qtbot: QtBot) -> None:
    page, vm, fake, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot, KEY)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CONFIRM), Qt.MouseButton.LeftButton)
    assert page.message_label.isVisibleTo(page)
    assert page.message_label.text() == NOTICE_SAVED
    # A click on another row, then back on the record: that is what dismisses the notice.
    _click_row(qtbot, page, _other_row_ref(page))
    _click_row(qtbot, page, record_ref(CHECKED_RECORD))
    _choose(page, qtbot, SECOND_FIELD)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CONFIRM), Qt.MouseButton.LeftButton)
    assert [call[0] for call in fake.calls] == ["confirm", "confirm"]
    assert page.message_label.isVisibleTo(page)
    assert page.message_label.text() == NOTICE_SAVED


# --- Vietnamese texts ------------------------------------------------------------------------


def _vietnamese() -> Catalog:
    catalog = english_catalog()
    catalog.set_language("vi")
    return catalog


def _totals_row(currency: str, *, to_check: int = 0, copies: int = 0) -> TotalsRow:
    return TotalsRow(
        currency=currency,
        count=2,
        subtotal_text=format_amount(Decimal("2000"), currency),
        vat_text=format_amount(Decimal("200"), currency),
        total_text=format_amount(Decimal("2200"), currency),
        to_check=to_check,
        copies=copies,
    )


def test_the_vietnamese_totals_lines_have_their_exact_texts() -> None:
    catalog = _vietnamese()
    text = totals_text(catalog, (_totals_row("VND", to_check=2, copies=1),), without_currency=3)
    assert text.split("\n") == [
        "VND: 2 hóa đơn · tiền hàng 2.000 · thuế GTGT 200 · tổng tiền 2.200",
        "VND: số tiền cần kiểm tra, không tính vào tổng: 2",
        "Bản sao của cùng một hóa đơn chỉ được tính một lần trong tổng.",
        "Hóa đơn có tổng tiền nhưng không có tiền tệ, không tính vào tổng: 3",
    ]


def test_the_vietnamese_tooltip_of_the_unsettled_mark_is_exact() -> None:
    model = InvoiceListModel(_vietnamese())
    model.set_rows([row_of(record(31, checks=1))])
    index = model.index(0, TOTAL_COLUMN)
    assert str(model.data(index)).endswith(UNSETTLED_MARK)
    assert model.data(index, Qt.ItemDataRole.ToolTipRole) == (
        "Chưa chốt: tổng tiền này không được tính vào tổng cho đến khi được kiểm tra."
    )


def test_the_vietnamese_sources_and_their_label_are_exact(qtbot: QtBot) -> None:
    boxes = SourceBoxes(_vietnamese(), lambda source, ticked: None)
    qtbot.addWidget(boxes)
    assert "Nguồn" in [label.text() for label in boxes.findChildren(QLabel)]
    names = [boxes.boxes()[source].text() for source in InvoiceSource]
    assert names == ["XML", "PDF", "Bản quét"]


# --- object names ----------------------------------------------------------------------------


def _screen_names() -> list[str]:
    """Every object name of the Invoices and Contracts screens, from the constants module."""
    return [
        value
        for attribute, value in vars(object_names).items()
        if attribute.startswith(("INVOICE_", "CONTRACT_")) and isinstance(value, str)
    ]


def test_no_object_name_of_the_invoice_or_contract_screens_is_set_twice(qtbot: QtBot) -> None:
    text = english_catalog()
    passage = PassageViewModel(
        service=FakePassageService(), layout=FakeLayout(), runner=sync_runner
    )
    contracts = ContractsViewModel(
        FakeContractSource(), ContractAnswers(), ContractOpener(), text, runner=sync_runner
    )
    window, vm = _window(qtbot, _source(), passage=passage, contracts=contracts)
    vm.select(record_ref(CHECKED_RECORD))
    everything: list[QObject] = list(window.findChildren(QObject))
    names = _screen_names()
    counts = {name: sum(1 for item in everything if item.objectName() == name) for name in names}
    assert [name for name, count in counts.items() if count > 1] == []
    assert counts[object_names.INVOICE_RECORD_FIELDS] == 1
    assert counts[object_names.INVOICE_PASSAGE_PANE] == 1
    assert counts[object_names.CONTRACT_FIELDS] == 1
