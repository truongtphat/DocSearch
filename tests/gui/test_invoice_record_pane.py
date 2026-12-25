"""The detail of a PDF or scan invoice on the Invoices tab (M15-T36), offscreen: the header, the
fields and the four answers by mouse and by key, a refusal at its field, the notices, the page
beside the record with its own view model, the menu and the double click, and the switch between an
XML invoice and a record. The services are fakes; the paths and the tax codes are made up.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QWidget
from pytestqt.qtbot import QtBot

from docsearch.common.errors import FieldAnswerCode
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_PASSAGE_PANE,
    INVOICE_RECORD_CONFIRM,
    INVOICE_RECORD_CORRECTION,
    INVOICE_RECORD_FIELDS,
    INVOICE_RECORD_REJECT,
    INVOICE_RECORD_UNDO,
)
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.contract_field_rows import FieldRow
from docsearch.gui.views.invoice_record_header import InvoiceRecordHeader
from docsearch.gui.views.invoice_table import TO_CHECK_COLUMN
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.passage_pane import PassagePane
from docsearch.gui.widgets.buttons import ActionButton
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_page import FakeLayout, FakePassageService
from tests.gui.test_contracts_vm import FakeAnswers
from tests.gui.test_invoice_records_vm import (
    KEY,
    path_of,
    record,
    record_detail,
    record_ref,
    source_with,
)
from tests.gui.test_invoices_vm import FakeInvoiceSource, FakeOpener, detail, summary, xml

pytestmark = pytest.mark.gui

CHECKED_RECORD = 31
COPY_OF_RECORD = 32
NOTICE_SAVED = "The answer is saved."
ANSWER_NO_INDEX_KEY = "invoices.answer_no_index"
# The chosen field of the tests: the total, a field to check (its first row of the list).
TOTAL = KEY


def _source() -> FakeInvoiceSource:
    return source_with(
        rows=(record(CHECKED_RECORD, checks=1, copies=1),),
        details={CHECKED_RECORD: record_detail(CHECKED_RECORD, checks=1, copies=(COPY_OF_RECORD,))},
    )


def _page(
    qtbot: QtBot,
    source: FakeInvoiceSource,
    *,
    answers: FakeAnswers | None = None,
    opener: FakeOpener | None = None,
    catalog: Catalog | None = None,
) -> tuple[InvoicesPage, InvoicesViewModel, FakeAnswers, FakeOpener]:
    text = english_catalog() if catalog is None else catalog
    fake_answers = FakeAnswers() if answers is None else answers
    fake_opener = FakeOpener() if opener is None else opener
    vm = InvoicesViewModel(
        source, fake_answers, fake_opener, text, runner=sync_runner, page_size=10
    )
    passage = PassageViewModel(
        service=FakePassageService(), layout=FakeLayout(), runner=sync_runner
    )
    page = InvoicesPage(vm, text, passage=passage)
    qtbot.addWidget(page)
    page.show()
    # An active window gives the keyboard focus, so the focus rules can be seen.
    qtbot.waitActive(page)
    vm.refresh()
    return page, vm, fake_answers, fake_opener


def _choose_row(page: InvoicesPage, key: tuple[str, int]) -> FieldRow:
    """The row of field ``key`` as the list shows it now (a redraw replaces the rows)."""
    return next(item for item in page.record._list.rows() if item.field.key == key)


def _choose(page: InvoicesPage, qtbot: QtBot, key: tuple[str, int] = TOTAL) -> FieldRow:
    row = _choose_row(page, key)
    qtbot.mouseClick(row, Qt.MouseButton.LeftButton)
    return _choose_row(page, key)


def _button(page: InvoicesPage, name: str) -> ActionButton:
    button = page.findChild(ActionButton, name)
    assert button is not None
    return button


# --- the header ------------------------------------------------------------------------------


def test_a_record_shows_its_pane_and_the_xml_pane_is_hidden(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    assert page.record.isVisibleTo(page)
    assert not page.detail.isVisibleTo(page)


def test_the_header_shows_the_number_the_source_the_file_and_its_copies(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, vm, _answers, _opener = _page(qtbot, _source(), catalog=catalog)
    vm.select(record_ref(CHECKED_RECORD))
    header = page.record.header
    assert isinstance(header, InvoiceRecordHeader)
    number = f"1/C26TAA/{CHECKED_RECORD:07d}"
    assert header._title.text() == catalog.t("invoices.record_title", number=number)
    assert (
        header._source.text()
        == f"{catalog.t('contracts.label_source')}: {catalog.t('invoices.source_pdf')}"
    )
    assert header._file.text() == f"record-{CHECKED_RECORD}.pdf"
    assert header._file.toolTip() == str(path_of(CHECKED_RECORD))
    copies = f"{catalog.t('contracts.label_copies')}: {path_of(COPY_OF_RECORD)}"
    assert header._copies.text() == copies
    assert header._copies.isVisibleTo(page)


def test_the_problems_are_shown_as_sentences_in_the_header(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    view = vm.selected
    assert view is not None
    assert page.record.header._problems.text() == "\n".join(view.flags)
    assert view.flags


def test_the_file_buttons_open_the_record_and_show_its_folder(qtbot: QtBot) -> None:
    page, vm, _answers, opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    page.record.header.open_file_button.click()
    page.record.header.folder_button.click()
    assert opener.calls == [
        (path_of(CHECKED_RECORD), 1, False),
        (path_of(CHECKED_RECORD), 1, True),
    ]


# --- answers by mouse and by key --------------------------------------------------------------


def test_a_field_chosen_by_mouse_and_confirmed_by_its_button(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CONFIRM), Qt.MouseButton.LeftButton)
    assert answers.calls[-1][:3] == ("confirm", CHECKED_RECORD, TOTAL)


def test_the_answer_keys_work_on_the_field_list(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_C)
    qtbot.keyClick(field_list, Qt.Key.Key_R)
    assert [call[0] for call in answers.calls] == ["confirm", "reject"]


def test_undo_is_off_for_a_field_without_an_answer_and_its_key_does_nothing(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    assert not _button(page, INVOICE_RECORD_UNDO).isEnabled()
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_U)
    assert answers.calls == []


def test_a_correction_by_key_is_typed_and_saved_with_enter(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_E)
    edit = page.record._answers._correction
    assert edit.objectName() == INVOICE_RECORD_CORRECTION
    edit.clear()
    qtbot.keyClicks(edit, "1200")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert answers.calls[-1][:3] == ("correct", CHECKED_RECORD, TOTAL)
    assert answers.calls[-1][4] == "1200"


def test_esc_closes_the_correction_without_saving(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_E)
    # Esc reports that the line closed; the pane hands the keyboard back to the field list.
    with qtbot.waitSignal(page.record._answers.correction_closed, timeout=1000):
        qtbot.keyClick(page.record._answers._correction, Qt.Key.Key_Escape)
    assert not page.record._answers.is_correcting()
    assert answers.calls == []


def test_the_reject_button_answers_the_chosen_field(qtbot: QtBot) -> None:
    page, vm, answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_REJECT), Qt.MouseButton.LeftButton)
    assert answers.calls[-1][:3] == ("reject", CHECKED_RECORD, TOTAL)


# --- refusals and notices --------------------------------------------------------------------


def test_a_refusal_keeps_the_typed_text_and_shows_at_its_field(qtbot: QtBot) -> None:
    answers = FakeAnswers(refuse=FieldAnswerCode.NO_INDEX)
    page, vm, _answers, _opener = _page(qtbot, _source(), answers=answers)
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    field_list = page.record.findChild(QWidget, INVOICE_RECORD_FIELDS)
    assert field_list is not None
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_E)
    edit = page.record._answers._correction
    edit.clear()
    qtbot.keyClicks(edit, "1200")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert edit.text() == "1200"
    assert page.record._answers.is_correcting()
    assert vm.answer_error_key == TOTAL
    # The list was drawn again after the refusal: the refusal is in the row of its field.
    shown = [label.text() for label in _choose_row(page, TOTAL).findChildren(QLabel)]
    assert english_catalog().t(ANSWER_NO_INDEX_KEY) in shown


def test_a_saved_answer_shows_its_notice_again_after_a_dismiss(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CONFIRM), Qt.MouseButton.LeftButton)
    assert page.message_label.text() == NOTICE_SAVED
    page._message.dismiss()
    page.redraw()
    assert not page.message_label.isVisibleTo(page)
    qtbot.mouseClick(_button(page, INVOICE_RECORD_CONFIRM), Qt.MouseButton.LeftButton)
    assert page.message_label.isVisibleTo(page)
    assert page.message_label.text() == NOTICE_SAVED


# --- the page beside a record ----------------------------------------------------------------


def test_the_page_beside_a_record_is_its_own_and_shows_only_with_the_record(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    assert page.pane is not None
    assert page.pane.objectName() == INVOICE_PASSAGE_PANE
    assert isinstance(page.pane, PassagePane)
    assert not page.pane.isVisibleTo(page)
    vm.select(record_ref(CHECKED_RECORD))
    assert page.pane.isVisibleTo(page)
    assert page.table.isColumnHidden(TO_CHECK_COLUMN)
    vm.select(None)
    assert not page.pane.isVisibleTo(page)
    assert not page.table.isColumnHidden(TO_CHECK_COLUMN)


def test_an_xml_invoice_has_no_page_and_no_record_pane(qtbot: QtBot) -> None:
    source = FakeInvoiceSource((summary(12),), details={12: detail(12)})
    page, vm, _answers, _opener = _page(qtbot, source)
    vm.select(xml(12))
    assert page.detail.isVisibleTo(page)
    assert not page.record.isVisibleTo(page)
    assert page.pane is not None
    assert not page.pane.isVisibleTo(page)


def test_xml_and_record_swap_without_showing_parts_of_both(qtbot: QtBot) -> None:
    source = FakeInvoiceSource(
        (summary(12),),
        details={12: detail(12)},
        records=(record(CHECKED_RECORD, checks=1),),
        record_details={CHECKED_RECORD: record_detail(CHECKED_RECORD, checks=1)},
    )
    page, vm, _answers, _opener = _page(qtbot, source)
    vm.select(record_ref(CHECKED_RECORD))
    assert page.record.isVisibleTo(page) and not page.detail.isVisibleTo(page)
    vm.select(xml(12))
    assert page.detail.isVisibleTo(page) and not page.record.isVisibleTo(page)
    vm.select(record_ref(CHECKED_RECORD))
    assert page.record.isVisibleTo(page) and not page.detail.isVisibleTo(page)


# --- menu, double click, language, teardown -------------------------------------------------


def test_the_menu_on_a_record_opens_its_pdf_and_folder_and_not_its_xml(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    monkeypatch.setattr(page._menu.menu, "popup", lambda position: None)
    page._show_menu(QPoint(0, 0))
    assert page._menu.pdf.isEnabled()
    assert page._menu.folder.isEnabled()
    assert not page._menu.xml.isEnabled()


def test_a_double_click_on_the_loaded_record_opens_its_pdf(qtbot: QtBot) -> None:
    page, vm, _answers, opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    model = page.table.model()
    position = next(row for row in range(model.rowCount()) if model.row_at(row).row_ref == "r31")
    page._on_double_clicked(model.index(position, 0))
    assert opener.calls == [(path_of(CHECKED_RECORD), 1, False)]


def test_switching_the_language_with_a_record_open_keeps_it_and_its_words(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, vm, _answers, _opener = _page(qtbot, _source(), catalog=catalog)
    vm.select(record_ref(CHECKED_RECORD))
    _choose(page, qtbot)
    catalog.set_language("vi")
    try:
        assert page.record.accessibleName() == catalog.t("invoices.a11y_record")
        assert page.record.header.open_file_button.text() == catalog.t("invoices.open_file")
        assert vm.selected is not None
        assert page.record.chosen_field() == TOTAL
    finally:
        catalog.set_language("en")


def test_dispose_stops_the_page_pane_and_the_page_is_no_longer_redrawn(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    vm.select(record_ref(CHECKED_RECORD))
    page.dispose()
    assert page.pane is not None
    assert not page.pane._timer.isActive()
    vm.select(None)


def _inside(widget: QWidget, viewport: QWidget) -> bool:
    """True when the whole widget lies in the visible part of ``viewport``."""
    top = widget.mapTo(viewport, QPoint(0, 0)).y()
    return top >= 0 and top + widget.height() <= viewport.height()


def test_a_record_opens_with_its_header_and_first_field_in_view_at_1366_by_768(
    qtbot: QtBot,
) -> None:
    page, vm, _answers, _opener = _page(qtbot, _source())
    page.resize(1366, 768)
    QApplication.processEvents()
    vm.select(record_ref(CHECKED_RECORD))
    QApplication.processEvents()
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    viewport = scroll.viewport()
    first_field = page.record.field_rows()[0]
    assert _inside(page.record.header, viewport)
    assert _inside(first_field, viewport)
