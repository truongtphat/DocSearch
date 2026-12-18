"""Keycaps, status pills, the tooltip check and the property helper (M14-T04).

The stacked-diacritic fit of pills and keycaps is in ``test_widgets_chips.py`` with the other
small controls, in both themes.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QLabel, QToolButton, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.widgets.buttons import ActionButton, ConfirmButton
from docsearch.gui.widgets.chips import FilterChip, PageChip
from docsearch.gui.widgets.keycap import Keycap, KeycapRow
from docsearch.gui.widgets.pill import MIN_PILL_HEIGHT_PX, StatusPill, Tone
from docsearch.gui.widgets.polish import set_properties
from docsearch.gui.widgets.tooltips import icon_buttons_without_tooltip
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture named in pytestmark

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("theme_app")]


def test_keycap_text_and_accessible_name(qtbot: QtBot) -> None:
    keycap = Keycap("Ctrl")
    qtbot.addWidget(keycap)
    assert keycap.text() == "Ctrl"
    assert keycap.accessibleName() == "Ctrl"
    assert keycap.property("role") == "keycap"


def test_keycap_row_has_a_plus_between_keys(qtbot: QtBot) -> None:
    row = KeycapRow(("Ctrl", "Alt", "F"))
    qtbot.addWidget(row)
    assert [label.text() for label in row.findChildren(QLabel)] == [
        "Ctrl",
        "+",
        "Alt",
        "+",
        "F",
    ]
    assert row.accessibleName() == "Ctrl+Alt+F"


def test_status_pill_tone_and_text(qtbot: QtBot) -> None:
    pill = StatusPill("Ready")
    qtbot.addWidget(pill)
    assert pill.tone is Tone.NEUTRAL
    assert pill.property("tone") == "neutral"
    assert pill.property("role") == "pill"
    pill.set_tone(Tone.WARNING)
    assert pill.tone is Tone.WARNING
    assert pill.property("tone") == "warning"
    pill.set_text("Waiting")
    assert pill.text() == "Waiting"


def test_status_pill_min_height_follows_a_large_font(qtbot: QtBot) -> None:
    pill = StatusPill("Ready")
    qtbot.addWidget(pill)
    assert pill.minimumHeight() >= MIN_PILL_HEIGHT_PX
    font = pill.font()
    font.setPointSize(40)
    pill.setFont(font)
    expected = pill.fontMetrics().height() + 8
    assert expected > MIN_PILL_HEIGHT_PX
    assert pill.minimumHeight() == expected


def test_icon_buttons_without_tooltip_finds_only_unlabelled_buttons(qtbot: QtBot) -> None:
    root = QWidget()
    qtbot.addWidget(root)
    layout = QVBoxLayout(root)
    icon_only = ActionButton("")
    icon_only.setObjectName("icon-only")
    layout.addWidget(icon_only)
    layout.addWidget(ActionButton("Save"))
    layout.addWidget(ActionButton("", tooltip="Close"))
    tool = QToolButton()
    layout.addWidget(tool)
    assert sorted(icon_buttons_without_tooltip(root)) == sorted(["icon-only", "QToolButton"])


def test_every_widget_of_this_task_passes_the_tooltip_check_when_given_a_tooltip(
    qtbot: QtBot,
) -> None:
    root = QWidget()
    qtbot.addWidget(root)
    layout = QVBoxLayout(root)
    widgets: list[QWidget] = [
        ActionButton("", tooltip="Close"),
        ConfirmButton("", confirm_text="Sure?", tooltip="Delete"),
        FilterChip("PDF"),
        PageChip(25, "p. {page}"),
    ]
    for widget in widgets:
        layout.addWidget(widget)
    assert icon_buttons_without_tooltip(root) == []


def test_set_properties_sets_and_clears_values(qtbot: QtBot) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    set_properties(widget, {"variant": "ghost", "primary": None})
    assert widget.property("variant") == "ghost"
    set_properties(widget, {"variant": None})
    assert widget.property("variant") is None
