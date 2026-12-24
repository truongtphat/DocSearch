"""The Contracts screen (M15-T23), offscreen: the list, the totals, the paging, the chosen contract,
the answers by mouse and keyboard, the export and the redraws. The view model is real with a
synchronous runner; the services are the fakes of ``test_contracts_vm``. Fictional data only.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.common.errors import FieldAnswerCode
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    CONTRACT_CONFIRM,
    CONTRACT_CORRECT,
    CONTRACT_CORRECTION,
    CONTRACT_EXPORT,
    CONTRACT_FIELDS,
    CONTRACT_NEXT,
    CONTRACT_OPEN_FILE,
    CONTRACT_PREV,
    CONTRACT_REJECT,
    CONTRACT_SHOW_FOLDER,
    CONTRACT_TABLE,
    CONTRACT_UNDO,
)
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.views.contract_field_rows import FieldRow
from docsearch.gui.views.contract_table import DETAIL_ONLY_COLUMNS, STRETCH_COLUMN, UNSETTLED_MARK
from docsearch.gui.views.contracts_page import ChooseFile, ContractsPage, default_split
from docsearch.text.amounts import format_amount
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_contracts_vm import (
    VALUE,
    FakeAnswers,
    FakeContractSource,
    FakeOpener,
    detail_of,
    path_of,
    totals_of,
)
from tests.gui.test_passage_vm import FakeLayout, FakePassageService

pytestmark = pytest.mark.gui

PAGE = 2
ROWS = (detail_of(1), detail_of(2, checks=1, copies=(7,)))
PARTY_B_KEY = ("party_name", 1)
MONEY = format_amount(Decimal("1000000.00"), "VND")  # the value as the list and the detail show it


def _page(
    qtbot: QtBot,
    source: FakeContractSource,
    *,
    catalog: Catalog | None = None,
    answers: FakeAnswers | None = None,
    opener: FakeOpener | None = None,
    choose: ChooseFile | None = None,
    show: bool = True,
    passage: PassageViewModel | None = None,
) -> tuple[ContractsPage, ContractsViewModel, FakeAnswers, FakeOpener]:
    text = english_catalog() if catalog is None else catalog
    fake_answers = FakeAnswers() if answers is None else answers
    fake_opener = FakeOpener() if opener is None else opener
    vm = ContractsViewModel(
        source, fake_answers, fake_opener, text, runner=sync_runner, page_size=PAGE
    )
    passage_vm = _default_passage() if passage is None else passage
    page = ContractsPage(vm, text, choose_file=choose, passage=passage_vm)
    qtbot.addWidget(page)
    if show:
        page.show()
    return page, vm, fake_answers, fake_opener


def _default_passage() -> PassageViewModel:
    runner: Runner = sync_runner
    return PassageViewModel(service=FakePassageService(), layout=FakeLayout(), runner=runner)


def _passage_page(
    qtbot: QtBot, source: FakeContractSource | None = None
) -> tuple[ContractsPage, PassageViewModel, FakePassageService]:
    """A page whose passage view model is real, with a service that records the page requests."""
    service = FakePassageService()
    passage = PassageViewModel(service=service, layout=FakeLayout(), runner=sync_runner)
    page, _vm, _answers, _opener = _page(
        qtbot, FakeContractSource(ROWS) if source is None else source, passage=passage
    )
    return page, passage, service


def _button(page: QWidget, name: str) -> QPushButton:
    button = page.findChild(QPushButton, name)
    assert button is not None, name
    return button


def _select_row(page: ContractsPage, position: int) -> None:
    page.table.selectRow(position)


def _field_row(page: ContractsPage, key: tuple[str, int]) -> FieldRow:
    for row in page.detail._list.rows():
        if row.field.key == key:
            return row
    raise AssertionError(f"no row for {key}")


def _choose_value(qtbot: QtBot, page: ContractsPage) -> None:
    """Select the first contract and choose its value field with a mouse click on its row."""
    _select_row(page, 0)
    qtbot.mouseClick(_field_row(page, VALUE), Qt.MouseButton.LeftButton)


# --- the list --------------------------------------------------------------------------------


def test_rows_show_the_columns_in_their_order(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS, totals=(totals_of(),)))
    model = page.table.model()
    assert model.rowCount() == 2
    assert [model.headerData(c, Qt.Orientation.Horizontal) for c in range(8)] == [
        "Signed",
        "Number",
        "Parties",
        "Value",
        "Currency",
        "Ends",
        "To check",
        "Copies",
    ]
    cells = [model.data(model.index(0, column)) for column in range(8)]
    assert cells == [
        date(2026, 3, 4).isoformat(),
        "HD-1",
        "Alpha Co, Beta Co",
        MONEY,
        "VND",
        date(2027, 3, 4).isoformat(),
        "",
        "",
    ]


def test_an_unsettled_value_has_the_mark_and_a_tooltip(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    model = page.table.model()
    value = model.index(1, 3)
    assert model.data(value).endswith(UNSETTLED_MARK)
    assert model.data(value, Qt.ItemDataRole.ToolTipRole) == english_catalog().t(
        "contracts.unsettled_tip"
    )
    settled = model.index(0, 3)
    assert model.data(settled) == MONEY
    assert model.data(settled, Qt.ItemDataRole.ToolTipRole) is None


def test_zero_to_check_and_zero_copies_stay_empty(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    model = page.table.model()
    assert model.data(model.index(0, 6)) == ""
    assert model.data(model.index(0, 7)) == ""
    assert model.data(model.index(1, 6)) == "1"
    assert model.data(model.index(1, 7)) == "1"


def test_totals_have_one_line_per_currency_and_a_copies_line(qtbot: QtBot) -> None:
    source = FakeContractSource(
        ROWS, totals=(totals_of("VND", 2, copies=1), totals_of("USD", 1, 0))
    )
    page, _vm, _answers, _opener = _page(qtbot, source)
    lines = page.totals_label.text().split("\n")
    total = format_amount(Decimal("2000000.00"), "VND")
    assert lines[0] == f"VND: 2 contracts · total {total} · 1 with a value to check"
    assert len(lines) == 3
    assert lines[2] == english_catalog().t("contracts.copies_once")


def test_no_copies_line_when_no_copy_was_left_out(qtbot: QtBot) -> None:
    source = FakeContractSource(ROWS, totals=(totals_of("VND", 2, copies=0),))
    page, _vm, _answers, _opener = _page(qtbot, source)
    assert len(page.totals_label.text().split("\n")) == 1


def test_paging_moves_between_pages_and_the_buttons_follow(qtbot: QtBot) -> None:
    source = FakeContractSource(tuple(detail_of(n) for n in range(1, 6)))
    page, _vm, _answers, _opener = _page(qtbot, source)
    assert _button(page, CONTRACT_PREV).isEnabled() is False
    assert page.page_label.text() == "Page 1 of 3"
    assert page.count_label.text() == "5 contracts"
    _button(page, CONTRACT_NEXT).click()
    assert page.page_label.text() == "Page 2 of 3"
    assert _button(page, CONTRACT_PREV).isEnabled() is True


def test_selecting_a_row_shows_the_contract_in_full(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _select_row(page, 1)
    assert vm.selected_id == 2
    assert page.detail._body.isVisible() is True


def test_escape_clears_the_selection(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _select_row(page, 0)
    qtbot.keyClick(page.table, Qt.Key.Key_Escape)
    assert vm.selected_id is None


def test_the_list_is_read_only_when_the_screen_is_first_shown(qtbot: QtBot) -> None:
    source = FakeContractSource(ROWS)
    page, _vm, _answers, _opener = _page(qtbot, source, show=False)
    assert source.list_queries == []
    page.show()
    assert len(source.list_queries) == 1
    page.hide()
    page.show()
    assert len(source.list_queries) == 1


# --- export ----------------------------------------------------------------------------------


def test_export_writes_the_chosen_file_and_says_how_many(qtbot: QtBot, tmp_path: Path) -> None:
    target = tmp_path / "contracts.xlsx"
    source = FakeContractSource(ROWS)
    page, _vm, _answers, _opener = _page(qtbot, source, choose=lambda host: target)
    _button(page, CONTRACT_EXPORT).click()
    assert [written for _query, written, _overwrite in source.exports] == [target]
    assert page.message_label.isHidden() is False
    assert page.message_label.text() == "Exported 2 contracts"


def test_a_cancelled_export_writes_nothing(qtbot: QtBot) -> None:
    source = FakeContractSource(ROWS)
    page, _vm, _answers, _opener = _page(qtbot, source, choose=lambda host: None)
    _button(page, CONTRACT_EXPORT).click()
    assert source.exports == []


# --- the chosen contract and the answers -----------------------------------------------------


def test_the_open_and_show_buttons_use_the_selected_file(qtbot: QtBot) -> None:
    page, _vm, _answers, opener = _page(qtbot, FakeContractSource(ROWS))
    assert _button(page, CONTRACT_OPEN_FILE).isEnabled() is False
    _select_row(page, 0)
    _button(page, CONTRACT_OPEN_FILE).click()
    _button(page, CONTRACT_SHOW_FOLDER).click()
    assert opener.calls == [(path_of(1), 1, False), (path_of(1), 1, True)]


def test_confirm_by_mouse_on_the_chosen_field(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    assert _button(page, CONTRACT_CONFIRM).isEnabled() is True
    _button(page, CONTRACT_CONFIRM).click()
    assert [call[0] for call in answers.calls] == ["confirm"]
    assert answers.calls[0][2] == VALUE


def test_the_answer_keys_work_on_the_field_list(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert field_list is not None
    qtbot.keyClick(field_list, Qt.Key.Key_R)
    assert [call[0] for call in answers.calls] == ["reject"]


def test_keys_typed_in_the_correction_line_do_not_answer(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert field_list is not None
    qtbot.keyClick(field_list, Qt.Key.Key_E)
    edit = page.findChild(QWidget, CONTRACT_CORRECTION)
    assert edit is not None and edit.isVisible()
    qtbot.keyClick(edit, Qt.Key.Key_C)
    assert answers.calls == []


def test_up_and_down_move_the_chosen_field(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _select_row(page, 0)
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert field_list is not None
    qtbot.keyClick(field_list, Qt.Key.Key_Down)
    first = page.detail.chosen_field()
    qtbot.keyClick(field_list, Qt.Key.Key_Down)
    assert page.detail.chosen_field() != first
    qtbot.keyClick(field_list, Qt.Key.Key_Up)
    assert page.detail.chosen_field() == first


def test_after_an_answer_the_same_field_stays_chosen(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    _button(page, CONTRACT_CONFIRM).click()
    assert page.detail.chosen_field() == VALUE


def test_the_saved_notice_shows_each_time_an_answer_is_saved(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    _button(page, CONTRACT_CONFIRM).click()
    assert page.message_label.text() == "The answer is saved."
    _button(page, CONTRACT_CONFIRM).click()
    assert len(answers.calls) == 2
    assert page.message_label.isHidden() is False
    assert page.message_label.text() == "The answer is saved."


def test_undo_is_enabled_only_for_an_answered_field(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    assert _button(page, CONTRACT_UNDO).isEnabled() is False
    assert _button(page, CONTRACT_REJECT).isEnabled() is True


def test_correct_enter_saves_and_esc_closes_without_saving(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _choose_value(qtbot, page)
    _button(page, CONTRACT_CORRECT).click()
    edit = page.findChild(QWidget, CONTRACT_CORRECTION)
    assert edit is not None
    assert edit.text() == MONEY
    qtbot.keyClick(edit, Qt.Key.Key_Escape)
    assert edit.isVisible() is False
    assert answers.calls == []
    _button(page, CONTRACT_CORRECT).click()
    edit.clear()
    qtbot.keyClicks(edit, "2500000")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert [call[0] for call in answers.calls] == ["correct"]
    assert answers.calls[0][4] == "2500000"
    assert edit.isVisible() is False


def test_a_refused_correction_shows_its_message_at_the_field_and_keeps_the_text(
    qtbot: QtBot,
) -> None:
    answers = FakeAnswers(refuse=FieldAnswerCode.AMOUNT_FORM)
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS), answers=answers)
    _choose_value(qtbot, page)
    _button(page, CONTRACT_CORRECT).click()
    edit = page.findChild(QWidget, CONTRACT_CORRECTION)
    assert edit is not None
    edit.clear()
    qtbot.keyClicks(edit, "12a")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    message = english_catalog().t("contracts.answer_amount_form")
    shown = [label.text() for label in _field_row(page, VALUE).findChildren(QLabel)]
    assert message in shown
    assert edit.isVisible() is True
    assert edit.text() == "12a"


def test_a_language_change_redraws_and_keeps_the_selection(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS), catalog=catalog)
    _select_row(page, 0)
    catalog.set_language("vi")
    try:
        assert vm.selected_id == 1
        assert page.table.model().headerData(0, Qt.Orientation.Horizontal) == catalog.t(
            "contracts.col_signed"
        )
        assert page.table.model().headerData(0, Qt.Orientation.Horizontal) != "Signed"
    finally:
        catalog.set_language("en")


def test_closing_the_screen_stops_it_from_redrawing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(ContractsPage, "redraw", lambda self: calls.append(1))
    page, vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    page.dispose()
    calls.clear()
    vm.reset_filters()
    assert calls == []


def test_the_answer_buttons_and_correction_have_accessible_names(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    for name in (CONTRACT_CONFIRM, CONTRACT_CORRECT, CONTRACT_REJECT, CONTRACT_UNDO):
        assert _button(page, name).accessibleName() != ""
    assert page.findChild(QWidget, CONTRACT_CORRECTION) is not None
    assert page.table.accessibleName() == english_catalog().t("contracts.a11y_list")
    assert page.findChild(QWidget, CONTRACT_TABLE) is page.table


def test_the_answer_buttons_show_their_keys_in_the_tooltips(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    assert _button(page, CONTRACT_CONFIRM).toolTip() == "Confirm (C)"
    assert _button(page, CONTRACT_UNDO).toolTip() == "Undo (U)"


def test_the_list_reports_the_chosen_field_key_for_the_passage_jump(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    _select_row(page, 0)
    assert page.detail.chosen_field() is None
    qtbot.mouseClick(_field_row(page, PARTY_B_KEY), Qt.MouseButton.LeftButton)
    assert page.detail.chosen_field() == PARTY_B_KEY
    assert _button(page, CONTRACT_CORRECT).isEnabled() is True


def test_without_a_selection_the_detail_shows_only_the_hint(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    assert page.detail._hint.isHidden() is False
    assert page.detail._body.isHidden() is True


def test_a_contract_that_is_gone_clears_the_selection_with_a_message(qtbot: QtBot) -> None:
    page, vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    vm.select(999)
    assert vm.selected is None
    assert vm.error == "contracts.error_gone"
    assert page.detail._body.isHidden() is True


# --- focus after a correction ----------------------------------------------------------------


def _open_correction(qtbot: QtBot, page: ContractsPage) -> QWidget:
    page.activateWindow()
    qtbot.waitUntil(page.isActiveWindow, timeout=2000)
    _choose_value(qtbot, page)
    _button(page, CONTRACT_CORRECT).click()
    edit = page.findChild(QWidget, CONTRACT_CORRECTION)
    assert edit is not None and edit.isVisible()
    return edit


def test_choosing_another_row_keeps_the_table_focus_and_closes_the_line(qtbot: QtBot) -> None:
    page, _vm, _answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    edit = _open_correction(qtbot, page)
    spot = page.table.visualRect(page.table.model().index(1, 0)).center()
    qtbot.mouseClick(page.table.viewport(), Qt.MouseButton.LeftButton, pos=spot)
    assert page.detail.chosen_field() is None
    assert edit.isHidden() is True
    assert page.table.hasFocus() is True


def test_escape_closes_the_line_and_gives_the_focus_to_the_field_list(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    edit = _open_correction(qtbot, page)
    qtbot.keyClick(edit, Qt.Key.Key_Escape)
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert edit.isHidden() is True
    assert answers.calls == []
    assert field_list is not None and field_list.hasFocus() is True


def test_a_saved_correction_gives_the_focus_to_the_field_list(qtbot: QtBot) -> None:
    page, _vm, answers, _opener = _page(qtbot, FakeContractSource(ROWS))
    edit = _open_correction(qtbot, page)
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert len(answers.calls) == 1
    assert edit.isHidden() is True
    assert field_list is not None and field_list.hasFocus() is True


# --- the page beside the chosen field (M15-T26) -----------------------------------------------

PASSAGE_WAIT_MS = 300  # longer than the 150 ms wait before a page loads


def test_choosing_a_field_by_mouse_asks_for_its_page_after_a_short_wait(qtbot: QtBot) -> None:
    page, _passage, service = _passage_page(qtbot)
    _choose_value(qtbot, page)
    assert service.calls == []
    qtbot.waitUntil(lambda: len(service.calls) == 1)
    path, read, _width = service.calls[0]
    assert path == path_of(1)
    assert read.key == VALUE


def test_choosing_a_field_by_key_asks_for_its_page(qtbot: QtBot) -> None:
    page, _passage, service = _passage_page(qtbot)
    _select_row(page, 0)
    qtbot.keyClick(_list_of(page), Qt.Key.Key_Down)
    qtbot.waitUntil(lambda: len(service.calls) == 1)
    assert service.calls[0][1].key == page.detail.chosen_field()


def test_another_contract_clears_the_page_at_once(qtbot: QtBot) -> None:
    page, passage, _service = _passage_page(qtbot)
    _choose_value(qtbot, page)
    qtbot.waitUntil(lambda: passage.current is not None)
    _select_row(page, 1)
    assert passage.current is None
    assert passage.path is None


def test_clearing_the_selection_clears_the_page(qtbot: QtBot) -> None:
    page, passage, _service = _passage_page(qtbot)
    _choose_value(qtbot, page)
    qtbot.waitUntil(lambda: passage.current is not None)
    page.table.clearSelection()
    assert passage.current is None


def test_an_answer_does_not_load_the_page_again(qtbot: QtBot) -> None:
    page, _passage, service = _passage_page(qtbot)
    _choose_value(qtbot, page)
    qtbot.waitUntil(lambda: len(service.calls) == 1)
    _button(page, CONTRACT_CONFIRM).click()
    qtbot.wait(PASSAGE_WAIT_MS)
    assert len(service.calls) == 1


def test_the_pane_is_shown_only_while_a_contract_is_selected(qtbot: QtBot) -> None:
    page, _passage, _service = _passage_page(qtbot)
    assert page.pane is not None
    assert page.pane.isHidden()
    _select_row(page, 0)
    assert not page.pane.isHidden()
    page.table.clearSelection()
    assert page.pane.isHidden()


PARTIES_MIN_PX = 180


def _hidden_columns(page: ContractsPage) -> set[int]:
    count = page.table.model().columnCount()
    return {column for column in range(count) if page.table.isColumnHidden(column)}


def test_the_pane_hides_the_columns_the_detail_shows_and_keeps_the_parties_wide(
    qtbot: QtBot,
) -> None:
    page, _passage, _service = _passage_page(qtbot)
    page.resize(1280, 720)
    QApplication.processEvents()
    assert _hidden_columns(page) == set()
    _select_row(page, 0)
    QApplication.processEvents()
    assert _hidden_columns(page) == DETAIL_ONLY_COLUMNS
    assert page.table.columnWidth(STRETCH_COLUMN) >= PARTIES_MIN_PX
    page.table.clearSelection()
    QApplication.processEvents()
    assert _hidden_columns(page) == set()


def test_the_field_list_keeps_the_focus_while_a_page_loads(qtbot: QtBot) -> None:
    page, _passage, service = _passage_page(qtbot)
    _select_row(page, 0)
    field_list = _list_of(page)
    field_list.setFocus()
    qtbot.keyClick(field_list, Qt.Key.Key_Down)
    qtbot.waitUntil(lambda: len(service.calls) == 1)
    assert field_list.hasFocus()


def test_dispose_stops_the_wait_before_a_page_loads(qtbot: QtBot) -> None:
    page, _passage, service = _passage_page(qtbot)
    _choose_value(qtbot, page)
    page.dispose()
    qtbot.wait(PASSAGE_WAIT_MS)
    assert service.calls == []


def _list_of(page: ContractsPage) -> QWidget:
    field_list = page.findChild(QWidget, CONTRACT_FIELDS)
    assert field_list is not None
    return field_list


def test_the_default_split_gives_the_list_three_parts_to_the_pages_two() -> None:
    assert default_split(1000) == [600, 400]


def test_the_columns_take_three_to_two_when_the_pane_is_first_shown(qtbot: QtBot) -> None:
    page, _passage, _service = _passage_page(qtbot)
    page.resize(1000, 600)
    QApplication.processEvents()  # the screen lays the page out before anyone chooses a row
    _select_row(page, 0)
    QApplication.processEvents()  # the splitter applies the widths it was given
    assert page._columns is not None
    assert page.pane is not None and not page.pane.isHidden()
    left, right = page._columns.sizes()
    assert abs(left * 2 - right * 3) <= (left + right) * 0.02
