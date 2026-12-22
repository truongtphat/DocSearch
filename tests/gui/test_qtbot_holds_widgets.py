"""The shared ``qtbot`` holds added widgets, so none is collected while it is painted (M14-T14)."""

from __future__ import annotations

import gc
import weakref

import pytest
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

pytestmark = pytest.mark.gui


def test_an_added_widget_survives_a_collection_when_the_test_drops_it(qtbot: QtBot) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    alive = weakref.ref(widget)

    del widget
    gc.collect()

    assert alive() is not None
