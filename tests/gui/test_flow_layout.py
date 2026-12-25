"""The flow layout of the Invoices filter row (M15-T36): widgets stay whole, run from left to right,
start a new line when the width ends, and need no more width than the widest one."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.widgets.flow_layout import FlowLayout

pytestmark = pytest.mark.gui

SPACING = 4


def _row(qtbot: QtBot, widths: list[int]) -> tuple[QWidget, FlowLayout, list[QPushButton]]:
    host = QWidget()
    qtbot.addWidget(host)
    layout = FlowLayout(host, spacing=SPACING)
    layout.setContentsMargins(0, 0, 0, 0)
    buttons: list[QPushButton] = []
    for width in widths:
        button = QPushButton("x", host)
        button.setFixedWidth(width)
        layout.addWidget(button)
        buttons.append(button)
    return host, layout, buttons


def _place(layout: FlowLayout, width: int) -> None:
    height = layout.heightForWidth(width)
    layout.setGeometry(QRect(0, 0, width, height))


def test_widgets_stay_on_one_line_while_the_width_is_enough(qtbot: QtBot) -> None:
    _host, layout, buttons = _row(qtbot, [100, 100, 100])
    _place(layout, 400)
    assert len({button.geometry().y() for button in buttons}) == 1
    assert [button.geometry().x() for button in buttons] == [0, 104, 208]


def test_a_widget_that_does_not_fit_starts_the_next_line(qtbot: QtBot) -> None:
    _host, layout, buttons = _row(qtbot, [100, 100, 100])
    _place(layout, 250)
    first, second, third = (button.geometry() for button in buttons)
    assert first.y() == second.y() == 0
    assert third.y() > first.y()
    assert third.x() == 0
    assert third.width() == 100


def test_the_minimum_width_is_the_widest_widget_not_the_sum(qtbot: QtBot) -> None:
    _host, layout, _buttons = _row(qtbot, [100, 240, 60])
    assert layout.minimumSize().width() == 240


def test_a_narrower_row_needs_more_height(qtbot: QtBot) -> None:
    _host, layout, _buttons = _row(qtbot, [100, 100, 100])
    assert layout.heightForWidth(120) > layout.heightForWidth(400)


def test_a_wrapping_label_wider_than_the_row_takes_the_width_of_the_row(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    layout = FlowLayout(host, spacing=SPACING)
    layout.setContentsMargins(0, 0, 0, 0)
    label = QLabel("A message that is much wider than the row it is placed in. " * 3, host)
    label.setWordWrap(True)
    layout.addWidget(label)
    _place(layout, 200)
    assert label.geometry().width() == 200
    assert label.geometry().height() > label.sizeHint().height()


def _sized(qtbot: QtBot, sizes: list[tuple[int, int]]) -> tuple[FlowLayout, list[QPushButton]]:
    """A zero-margin row of buttons with the given (width, height) each."""
    host = QWidget()
    qtbot.addWidget(host)
    layout = FlowLayout(host, spacing=SPACING)
    layout.setContentsMargins(0, 0, 0, 0)
    buttons: list[QPushButton] = []
    for width, height in sizes:
        button = QPushButton("x", host)
        button.setFixedSize(width, height)
        layout.addWidget(button)
        buttons.append(button)
    return layout, buttons


def test_a_shorter_widget_is_centred_vertically_in_its_line(qtbot: QtBot) -> None:
    layout, buttons = _sized(qtbot, [(100, 40), (100, 20)])
    _place(layout, 400)
    assert buttons[0].geometry().y() == 0
    assert buttons[1].geometry().y() == 10


def test_a_hidden_widget_takes_no_space_and_no_gap(qtbot: QtBot) -> None:
    layout, buttons = _sized(qtbot, [(100, 20), (100, 20), (100, 20)])
    buttons[1].hide()
    _place(layout, 400)
    assert buttons[2].geometry().x() == 100 + SPACING


def test_a_hidden_widget_does_not_count_in_the_minimum_width(qtbot: QtBot) -> None:
    layout, buttons = _sized(qtbot, [(100, 20), (240, 20)])
    assert layout.minimumSize().width() == 240
    buttons[1].hide()
    assert layout.minimumSize().width() == 100


def test_a_trailing_widget_sits_at_the_right_edge_when_the_row_fits_one_line(
    qtbot: QtBot,
) -> None:
    layout, buttons = _sized(qtbot, [(100, 20), (100, 20)])
    export = QPushButton("export", buttons[0].parentWidget())
    export.setFixedSize(60, 20)
    layout.addWidget(export, trailing=True)
    _place(layout, 400)
    assert export.geometry().right() == 399
    assert buttons[1].geometry().x() == 104


def test_a_trailing_widget_stays_after_the_last_widget_when_the_row_wraps(qtbot: QtBot) -> None:
    layout, buttons = _sized(qtbot, [(100, 20), (100, 20)])
    export = QPushButton("export", buttons[0].parentWidget())
    export.setFixedSize(200, 20)
    layout.addWidget(export, trailing=True)
    _place(layout, 250)
    assert export.geometry().x() == 0
    assert export.geometry().y() > buttons[0].geometry().y()
