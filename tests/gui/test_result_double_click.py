"""A double-click on a result opens it and a single click does not, as the guide says (M14-T21)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import QAbstractItemView
from pytestqt.qtbot import QtBot

from docsearch.gui.widgets.result_list_view import ResultListView

pytestmark = pytest.mark.gui


def test_a_double_click_activates_the_row_and_a_single_click_does_not(qtbot: QtBot) -> None:
    view = ResultListView(None, lambda _row, _expand: False)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    model = QStringListModel(["first", "second"])
    view.setModel(model)
    qtbot.addWidget(view)
    view.resize(300, 200)
    view.show()
    qtbot.waitExposed(view)
    opened: list[int] = []
    view.activated.connect(lambda index: opened.append(index.row()))
    middle = view.visualRect(model.index(1)).center()

    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=middle)
    assert opened == []

    qtbot.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton, pos=middle)
    assert opened == [1]
