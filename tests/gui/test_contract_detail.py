"""The detail pane of the Contracts screen (M15-T23), offscreen: a contract in full, its fields with
their states, the copies, the file buttons, the choice of a field by mouse and keys, the answer
buttons and the scroll position after an answer. Fictional contracts; the services are fakes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    CONTRACT_CONFIRM,
    CONTRACT_CORRECTION,
    CONTRACT_FIELDS,
    CONTRACT_UNDO,
)
from docsearch.gui.viewmodels.contract_views import FieldView
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.views.contract_detail import ContractDetailPane
from docsearch.gui.views.contract_field_rows import FieldRow
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.pill import StatusPill, Tone
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner
from tests.gui.test_contracts_vm import FakeAnswers, FakeContractSource, FakeOpener, detail_of

pytestmark = pytest.mark.gui

EN_DASH = "\u2013"
CONTRACT_VALUE = ("contract_value", 0)
FIRST_FIELD = ("contract_number", 0)


def _pane(
    qtbot: QtBot, source: FakeContractSource, catalog: Catalog | None = None
) -> tuple[ContractDetailPane, ContractsViewModel]:
    text = english_catalog() if catalog is None else catalog
    vm = ContractsViewModel(source, FakeAnswers(), FakeOpener(), text, runner=sync_runner)
    pane = ContractDetailPane(vm, text)
    qtbot.addWidget(pane)
    pane.show()
    return pane, vm


def _select(pane: ContractDetailPane, vm: ContractsViewModel, record_id: int) -> None:
    vm.select(record_id)
    pane.redraw()


def _row(pane: ContractDetailPane, key: tuple[str, int]) -> FieldRow:
    for row in pane._list.rows():
        if row.field.key == key:
            return row
    raise AssertionError(f"no row for {key}")


def _field_list(pane: ContractDetailPane) -> QWidget:
    field_list = pane.findChild(QWidget, CONTRACT_FIELDS)
    assert field_list is not None
    return field_list


def _labels(row: FieldRow) -> list[str]:
    return [label.text() for label in row.findChildren(QLabel)]


def _pill(row: FieldRow) -> StatusPill:
    pills = row.findChildren(StatusPill)
    assert len(pills) == 1
    return pills[0]


def _field_view(
    *,
    state_key: str = "contracts.state_sure",
    value: str = "1.000.000",
    read_value: str | None = None,
    reason_keys: tuple[str, ...] = (),
) -> FieldView:
    """A value field built by hand, for the rows that show a changed or refused answer."""
    return FieldView(
        key=CONTRACT_VALUE,
        label_key="contracts.field_contract_value",
        party=None,
        value=value,
        read_value=read_value,
        as_written="Total: 1,000,000 VND",
        page=2,
        state_key=state_key,
        reason_keys=reason_keys,
        can_confirm=True,
        can_reject=True,
        can_undo=False,
    )


# --- what a field shows ----------------------------------------------------------------------


def test_a_party_field_carries_its_number_in_its_name(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    row = _row(pane, ("party_name", 1))
    assert row.accessibleName() == f"Party 2 {EN_DASH} name"


def test_a_value_to_check_has_the_warning_pill_and_its_text(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(2, checks=1),)))
    _select(pane, vm, 2)
    pill = _pill(_row(pane, CONTRACT_VALUE))
    assert pill.text() == "To check"
    assert pill.tone is Tone.WARNING
    texts = _labels(_row(pane, CONTRACT_VALUE))
    assert any("The value is not after a label DocSearch knows." in text for text in texts)


def test_a_sure_value_has_the_success_pill(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    pill = _pill(_row(pane, CONTRACT_VALUE))
    assert pill.text() == "Sure"
    assert pill.tone is Tone.SUCCESS


def test_each_row_shows_the_page_and_the_passage_as_written_on_one_line(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    texts = _labels(_row(pane, CONTRACT_VALUE))
    assert "Page 1 · As written: 1000000.00" in texts


def test_a_changed_value_shows_what_docsearch_read(qtbot: QtBot) -> None:
    catalog = english_catalog()
    row = FieldRow(
        _field_view(
            state_key="contracts.state_corrected", value="2.500.000", read_value="1.000.000"
        ),
        catalog,
        chosen=False,
        error=None,
        on_choose=lambda key: None,
    )
    texts = _labels(row)
    assert "Value in use: 2.500.000 · DocSearch read: 1.000.000" in texts
    assert _pill(row).text() == "Corrected"
    assert _pill(row).tone is Tone.SUCCESS


def test_a_rejected_value_has_the_neutral_pill_and_the_reasons(qtbot: QtBot) -> None:
    catalog = english_catalog()
    row = FieldRow(
        _field_view(
            state_key="contracts.state_rejected",
            value="none",
            read_value="1.000.000",
            reason_keys=("contracts.reason_no_label",),
        ),
        catalog,
        chosen=False,
        error=None,
        on_choose=lambda key: None,
    )
    assert _pill(row).text() == "Rejected"
    assert _pill(row).tone is Tone.NEUTRAL
    assert "Why: The value is not after a label DocSearch knows." in _labels(row)


def test_a_refusal_is_shown_on_its_own_field(qtbot: QtBot) -> None:
    catalog = english_catalog()
    row = FieldRow(
        _field_view(), catalog, chosen=True, error="Refused here.", on_choose=lambda key: None
    )
    assert "Refused here." in _labels(row)


# --- copies and the file -------------------------------------------------------------------


def _copy_path(record_id: int) -> str:
    return str(Path("Contracts") / f"contract-{record_id}.docx")


def test_copies_are_one_muted_line_with_one_path_per_line(qtbot: QtBot) -> None:
    source = FakeContractSource((detail_of(1), detail_of(2, copies=(7, 8))))
    pane, vm = _pane(qtbot, source)
    _select(pane, vm, 2)
    copies = pane.header._copies
    assert copies.isHidden() is False
    assert copies.text() == f"Copies: {_copy_path(7)}\n{_copy_path(8)}"
    assert copies.property("role") == "muted"
    assert copies.wordWrap() is True


def test_copies_are_hidden_when_there_are_none(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    assert pane.header._copies.isHidden() is True


def test_the_copies_sit_in_the_header_card_and_there_is_no_copies_card(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(2, copies=(7,)),)))
    _select(pane, vm, 2)
    cards = pane._body.findChildren(Card)
    assert len(cards) == 2
    header_card = pane.header.findChildren(Card)[0]
    assert header_card.isAncestorOf(pane.header._copies)


def test_the_file_name_has_the_full_path_as_tooltip(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    assert pane.header._file.text() == "contract-1.docx"
    assert pane.header._file.toolTip() == str(Path("Contracts") / "contract-1.docx")


def test_the_file_name_source_and_buttons_share_one_row(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    file_label = pane.header._file.geometry()
    source = pane.header._source.geometry()
    open_rect = pane.open_file_button.geometry()
    folder = pane.folder_button.geometry()
    assert file_label.left() < source.left() < open_rect.left() < folder.left()
    assert open_rect.top() < file_label.bottom() and file_label.top() < open_rect.bottom()
    assert folder.top() < source.bottom() and source.top() < folder.bottom()


def test_the_header_is_one_card_with_the_title_on_top(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    assert pane.header._title.text() == "HD-1 · Sale of goods"
    assert pane.header._title.geometry().top() < pane.header._file.geometry().top()


def test_the_answer_bar_is_outside_the_scroll_area(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    assert pane._answers.parentWidget() is pane
    assert pane._scroll.isAncestorOf(pane._answers) is False
    assert pane._scroll.isAncestorOf(pane.header) is True


def test_the_answer_bar_is_hidden_without_a_contract(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    assert pane._answers.isHidden() is True
    assert pane._keys_hint.isHidden() is True
    _select(pane, vm, 1)
    assert pane._answers.isHidden() is False
    vm.select(None)
    pane.redraw()
    assert pane._answers.isHidden() is True


def test_the_heading_and_the_first_field_show_without_scrolling(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    pane.resize(640, 360)
    _select(pane, vm, 1)
    _settle()
    heading = next(label for label in pane._fields.findChildren(QLabel) if label.text())
    assert _visible_in_scroll_area(pane, heading)
    assert _visible_in_scroll_area(pane, _row(pane, FIRST_FIELD))


def _settle() -> None:
    """Let the window lay out what was just changed, such as a resize."""
    for _ in range(3):
        QApplication.processEvents()


def _visible_in_scroll_area(pane: ContractDetailPane, widget: QWidget) -> bool:
    viewport = pane._scroll.viewport()
    top = widget.mapTo(viewport, QPoint(0, 0)).y()
    return top >= 0 and top + widget.height() <= viewport.height()


# --- choosing and answering ------------------------------------------------------------------


def test_down_chooses_the_first_field_and_the_list_moves_on(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_Down)
    assert pane.chosen_field() == FIRST_FIELD
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_Down)
    assert pane.chosen_field() == ("signing_date", 0)


def test_a_click_on_a_row_chooses_it_and_marks_it(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    assert pane.chosen_field() == CONTRACT_VALUE
    assert _row(pane, CONTRACT_VALUE).property("chosen") == "true"
    assert _row(pane, FIRST_FIELD).property("chosen") is None


def test_the_buttons_follow_what_is_allowed_for_the_chosen_field(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    _select(pane, vm, 1)
    confirm = pane.findChild(QPushButton, CONTRACT_CONFIRM)
    undo = pane.findChild(QPushButton, CONTRACT_UNDO)
    assert confirm is not None and undo is not None
    assert confirm.isEnabled() is False
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    assert confirm.isEnabled() is True
    assert undo.isEnabled() is False


def test_a_chosen_field_is_dropped_when_another_contract_is_shown(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1), detail_of(2))))
    _select(pane, vm, 1)
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    _select(pane, vm, 2)
    assert pane.chosen_field() is None


def test_the_scroll_position_stays_after_an_answer(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1, checks=1),)))
    pane.resize(420, 240)
    _select(pane, vm, 1)
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    bar = pane._scroll.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0, timeout=2000)
    bar.setValue(bar.maximum())
    position = bar.value()
    assert position > 0
    vm.confirm(CONTRACT_VALUE)
    pane.redraw()
    assert pane.chosen_field() == CONTRACT_VALUE
    assert pane._scroll.verticalScrollBar().value() == position


def test_opening_the_correction_in_a_small_pane_brings_the_chosen_row_into_view(
    qtbot: QtBot,
) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1, checks=1),)))
    pane.resize(420, 240)
    _select(pane, vm, 1)
    _settle()
    last = pane.field_rows()[-1].field.key
    qtbot.mouseClick(_row(pane, last), Qt.MouseButton.LeftButton)
    bar = pane._scroll.verticalScrollBar()
    bar.setValue(bar.maximum())
    _settle()
    assert _visible_in_scroll_area(pane, _row(pane, last))
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_E)
    assert pane._answers.is_correcting() is True
    assert _visible_in_scroll_area(pane, _row(pane, last))


def test_the_pane_and_the_field_list_get_their_names_in_the_language_now_set(
    qtbot: QtBot,
) -> None:
    catalog = english_catalog()
    pane, _vm = _pane(qtbot, FakeContractSource((detail_of(1),)), catalog=catalog)
    assert pane.accessibleName() == "Contract details"
    catalog.set_language("vi")
    try:
        pane.apply_texts()
        assert pane.accessibleName() == catalog.t("contracts.a11y_detail")
        assert _field_list(pane).accessibleName() == catalog.t("contracts.a11y_fields")
        assert pane.accessibleName() != "Contract details"
    finally:
        catalog.set_language("en")


def test_a_correction_that_ends_while_the_pane_is_hidden_closes_its_line(qtbot: QtBot) -> None:
    runner = DeferredRunner()
    catalog = english_catalog()
    vm = ContractsViewModel(
        FakeContractSource((detail_of(1),)), FakeAnswers(), FakeOpener(), catalog, runner=runner
    )
    pane = ContractDetailPane(vm, catalog)
    qtbot.addWidget(pane)
    pane.show()
    vm.subscribe(pane.redraw)
    _select(pane, vm, 1)
    while runner.jobs:
        runner.run_at(0)
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_E)
    qtbot.keyClick(pane.findChild(QWidget, CONTRACT_CORRECTION), Qt.Key.Key_Return)
    assert len(runner.jobs) == 1
    assert pane._answers.is_correcting() is True
    pane.hide()
    runner.run_at(0)
    pane.show()
    assert pane._answers.is_correcting() is False
    edit = pane.findChild(QWidget, CONTRACT_CORRECTION)
    assert edit is not None and edit.isHidden() is True


def test_the_pane_has_the_accessible_name_of_the_detail(qtbot: QtBot) -> None:
    pane, _vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    assert pane.accessibleName() == english_catalog().t("contracts.a11y_detail")
    assert pane.findChild(QWidget, CONTRACT_FIELDS) is not None


def test_field_chosen_reports_each_change_of_the_chosen_field(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1),)))
    seen: list[object] = []
    pane.field_chosen.connect(seen.append)
    _select(pane, vm, 1)
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_Down)
    assert seen == [FIRST_FIELD]
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_Up)
    assert seen == [FIRST_FIELD]
    qtbot.keyClick(_field_list(pane), Qt.Key.Key_Down)
    assert seen == [FIRST_FIELD, ("signing_date", 0)]


def test_field_chosen_is_none_when_another_contract_or_no_contract_is_shown(qtbot: QtBot) -> None:
    pane, vm = _pane(qtbot, FakeContractSource((detail_of(1), detail_of(2))))
    seen: list[object] = []
    pane.field_chosen.connect(seen.append)
    _select(pane, vm, 1)
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    _select(pane, vm, 2)
    assert seen == [CONTRACT_VALUE, None]
    qtbot.mouseClick(_row(pane, CONTRACT_VALUE), Qt.MouseButton.LeftButton)
    _select(pane, vm, None)
    assert seen[-1] is None
    assert seen.count(None) == 2
