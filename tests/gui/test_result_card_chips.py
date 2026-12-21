"""Chips of a result card (M14-T10), offscreen: the filled chip of the shown page, the OCR mark of a
card, and a click on a chip (it previews that page and selects the card); the arrow keeps working.

The fake service and the window come from :mod:`tests.gui.test_result_cards`.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import TextSource
from docsearch.gui.theme import TOKENS
from docsearch.gui.widgets.card_paint import card_chips, card_row_height
from docsearch.gui.widgets.result_list import RowKind
from tests.gui.search_fakes import english_catalog
from tests.gui.test_result_cards import (
    FILE_UNITS,
    TWELVE_FILE_ROW,
    TWELVE_UNITS,
    WIDTH,
    _group,
    _groups,
    _is,
    _paint_row,
    _scaled_font,
    _white_canvas,
    _window,
)

pytestmark = pytest.mark.gui


def test_the_chip_of_the_shown_page_is_filled_and_the_others_are_not(qtbot: QtBot) -> None:
    window, _recording = _window(qtbot, _groups())
    page = window.search_page
    font = _scaled_font(1.0)
    rect = QRect(0, 0, WIDTH, card_row_height(font))
    group = _group(3, TWELVE_UNITS)
    layout = card_chips(rect, font, group, english_catalog(), 3)
    chip_three, chip_one = layout.chips[2].rect, layout.chips[0].rect
    page._delegate.set_active(group.file_path, 3)

    canvas = _white_canvas(WIDTH, rect.height())
    _paint_row(page._delegate, page._list_model.index(TWELVE_FILE_ROW), rect, font, canvas)

    centre_y = chip_three.center().y()
    assert _is(canvas.pixelColor(chip_three.left() + 2, centre_y), TOKENS.primary)
    assert not _is(canvas.pixelColor(chip_one.left() + 2, chip_one.center().y()), TOKENS.primary)


def test_a_card_from_ocr_text_is_drawn_with_the_ocr_mark(qtbot: QtBot) -> None:
    text_window, _text_recording = _window(qtbot, _groups(TextSource.TEXT))
    ocr_window, _ocr_recording = _window(qtbot, _groups(TextSource.OCR))
    font = _scaled_font(1.0)
    rect = QRect(0, 0, WIDTH, card_row_height(font))
    images = []
    for window in (text_window, ocr_window):
        canvas = _white_canvas(WIDTH, rect.height())
        _paint_row(
            window.search_page._delegate,
            window.search_page._list_model.index(0),
            rect,
            font,
            canvas,
        )
        images.append(canvas)

    assert images[0] != images[1]


def test_a_click_on_a_chip_previews_that_page_and_selects_the_card(qtbot: QtBot) -> None:
    window, recording = _window(qtbot, _groups())
    page = window.search_page
    view = page._list
    entry = page._list_model.entry_at(TWELVE_FILE_ROW)
    assert entry is not None and entry.group is not None
    rect = view.visualRect(page._list_model.index(TWELVE_FILE_ROW))
    layout = card_chips(rect, view.font(), entry.group, english_catalog(), None)
    assert len(layout.chips) >= 2, "the list is too narrow for two chips"
    chip = layout.chips[1]

    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=chip.rect.center())

    assert recording.asked[-1] == (entry.group.file_path, chip.unit)
    assert page._preview_vm is not None
    assert page._preview_vm.unit == chip.unit
    assert view.currentIndex().row() == TWELVE_FILE_ROW
    assert page._list_model.rowCount() == len(FILE_UNITS)


def test_a_click_on_the_card_text_selects_it_and_does_not_expand_it(qtbot: QtBot) -> None:
    window, _recording = _window(qtbot, _groups())
    page = window.search_page
    view = page._list
    rect = view.visualRect(page._list_model.index(1))

    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(rect.left() + 120, rect.top() + 8)
    )

    assert view.currentIndex().row() == 1
    assert page._list_model.rowCount() == len(FILE_UNITS)


def test_the_arrow_still_expands_a_card_with_its_chips(qtbot: QtBot) -> None:
    window, _recording = _window(qtbot, _groups())
    page = window.search_page
    view = page._list
    rect = view.visualRect(page._list_model.index(0))

    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(rect.right() - 6, rect.center().y())
    )

    assert page._list_model.kind_at(1) is RowKind.SUB
    assert page._list_model.rowCount() == len(FILE_UNITS) + len(FILE_UNITS[0])
