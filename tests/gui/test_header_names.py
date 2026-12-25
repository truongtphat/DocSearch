"""The names and copy paths in the header of a record (M15-T36, fix round 2): a file name that fits
its line is on one line; a name longer than the line breaks; the end of a long copy path can be
read. Fictional paths only, in the real window of 1366 x 768."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLabel, QScrollArea, QWidget
from pytestqt.qtbot import QtBot

from docsearch.domain.contract_query import ContractCopy
from docsearch.gui.widgets.name_label import NameLabel
from docsearch.gui.widgets.text_wrap import ZERO_WIDTH_SPACE
from tests.gui.test_invoice_window_fit import (  # noqa: F401 - the fixture applies to this module
    COPY,
    RECORD,
    _inside,
    _open_record,
    _source,
    restore_app_look,
)

pytestmark = pytest.mark.gui

SHORT_NAME = ("fictional-name-" * 4)[:41] + ".pdf"  # 45 characters, no space
LONG_NAME = "x" * 180 + ".pdf"  # longer than any line of the pane
LONG_COPY = "copy-" + "c" * 110 + "-end.pdf"  # 120 characters, no space


def _with_names(file_name: str, copy_name: str | None = None) -> object:
    """The source of the window test with another file name and, optionally, a long copy."""
    source = _source()
    detail = source.record_details[RECORD] if hasattr(source, "record_details") else None
    assert detail is not None
    changed = replace(detail, path=Path("Invoices") / file_name)
    if copy_name is not None:
        changed = replace(
            changed, copies=(ContractCopy(id=COPY, path=Path("Invoices") / copy_name),)
        )
    source.record_details = {RECORD: changed}
    return source


def _line_height(label: QLabel) -> int:
    return QFontMetrics(label.font()).height()


def test_a_name_that_fits_its_line_is_on_one_line_in_the_record_pane(qtbot: QtBot) -> None:
    assert len(SHORT_NAME) == 45
    page = _open_record(qtbot, _with_names(SHORT_NAME))
    label = page.record.header._file
    assert label.height() <= _line_height(label) + 2
    assert label.text().replace(ZERO_WIDTH_SPACE, "") == SHORT_NAME


def test_a_name_longer_than_the_line_breaks_inside_the_pane(qtbot: QtBot) -> None:
    page = _open_record(qtbot, _with_names(LONG_NAME))
    label = page.record.header._file
    assert label.height() > _line_height(label) + 2
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    assert _inside(label, scroll.viewport())


def test_the_end_of_a_long_copy_path_can_be_read(qtbot: QtBot) -> None:
    page = _open_record(qtbot, _with_names(SHORT_NAME, LONG_COPY))
    label = page.record.header._copies
    assert label.text().replace(ZERO_WIDTH_SPACE, "").endswith(LONG_COPY)
    assert label.height() > _line_height(label) + 2
    assert label.heightForWidth(label.width()) <= label.height()
    scroll = page.record.findChild(QScrollArea)
    assert scroll is not None
    assert _inside(label, scroll.viewport())


def test_a_45_character_name_in_a_pane_of_780_pixels_has_the_height_of_one_line(
    qtbot: QtBot,
) -> None:
    container = QWidget()
    qtbot.addWidget(container)
    container.resize(780, 120)
    label = NameLabel(container)
    label.setText(SHORT_NAME)
    label.setGeometry(0, 0, 780, label.sizeHint().height())
    label.resize(780, label.sizeHint().height())
    assert label.heightForWidth(780) == _line_height(label)


def test_the_full_copy_path_is_the_tooltip_of_the_copies_line(qtbot: QtBot) -> None:
    page = _open_record(qtbot, _with_names(SHORT_NAME, LONG_COPY))
    tooltip = page.record.header._copies.toolTip()
    assert tooltip.replace(ZERO_WIDTH_SPACE, "").endswith(LONG_COPY)
