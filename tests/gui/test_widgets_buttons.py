"""Action buttons (M14-T04): variant properties, tooltip text, states, danger confirmation.

The stylesheet is the real one (the shared ``theme_app`` fixture); the hover rules are checked as
text, the paint itself is covered by M14-T02.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import TOKENS, build_stylesheet
from docsearch.gui.widgets.buttons import ActionButton, ConfirmButton, Variant
from docsearch.gui.widgets.tooltips import tooltip_text
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture named in pytestmark
from tests.gui.test_theme_light import _rule_block

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("theme_app")]

CONFIRM = "Click again to confirm"


def _shown(qtbot: QtBot, widget: QWidget) -> QWidget:
    """Show ``widget`` in a window of its own, so clicks and focus behave as in the app."""
    window = QWidget()
    qtbot.addWidget(window)
    layout = QVBoxLayout(window)
    layout.addWidget(widget)
    window.show()
    qtbot.waitExposed(window)
    return window


@pytest.fixture
def window(qtbot: QtBot) -> Iterator[QWidget]:
    holder = QWidget()
    qtbot.addWidget(holder)
    yield holder


@pytest.mark.parametrize(
    ("variant", "primary", "variant_property"),
    [
        (Variant.PRIMARY, "true", None),
        (Variant.SECONDARY, None, None),
        (Variant.GHOST, None, "ghost"),
        (Variant.DANGER, None, "danger"),
    ],
)
def test_each_variant_sets_its_properties(
    qtbot: QtBot,
    variant: Variant,
    primary: str | None,
    variant_property: str | None,
) -> None:
    button = ActionButton("Save", variant)
    qtbot.addWidget(button)
    assert button.variant is variant
    assert button.property("primary") == primary
    assert button.property("variant") == variant_property


def test_switching_variant_clears_the_old_properties(qtbot: QtBot) -> None:
    button = ActionButton("Save", Variant.PRIMARY)
    qtbot.addWidget(button)
    button.set_variant(Variant.GHOST)
    assert button.property("primary") is None
    assert button.property("variant") == "ghost"
    button.set_variant(Variant.PRIMARY)
    assert button.property("primary") == "true"
    assert button.property("variant") is None
    button.set_variant(Variant.SECONDARY)
    assert button.property("primary") is None
    assert button.property("variant") is None


def test_tooltip_text_with_and_without_shortcut() -> None:
    assert tooltip_text("Save", "Ctrl+S") == "Save (Ctrl+S)"
    assert tooltip_text("Save") == "Save"
    assert tooltip_text("", "Ctrl+S") == "Ctrl+S"
    assert tooltip_text("", "") == ""


def test_action_button_shows_shortcut_in_its_tooltip(qtbot: QtBot) -> None:
    with_shortcut = ActionButton("Save", tooltip="Save file", shortcut="Ctrl+S")
    plain = ActionButton("Save", tooltip="Save file")
    qtbot.addWidget(with_shortcut)
    qtbot.addWidget(plain)
    assert with_shortcut.toolTip() == "Save file (Ctrl+S)"
    assert plain.toolTip() == "Save file"


@pytest.mark.parametrize(
    "selector",
    [
        "QPushButton:hover",
        'QPushButton[primary="true"]:hover',
        'QPushButton[variant="ghost"]:hover',
        'QPushButton[variant="danger"]:hover',
    ],
)
def test_every_variant_has_a_hover_rule(selector: str) -> None:
    block = _rule_block(build_stylesheet(TOKENS), selector)
    assert "background" in block, selector


@pytest.mark.parametrize("variant", list(Variant))
def test_disabled_button_does_not_emit(qtbot: QtBot, variant: Variant) -> None:
    button = ActionButton("Save", variant)
    window = _shown(qtbot, button)
    assert window.isVisible()
    button.setEnabled(False)
    assert not button.isEnabled()
    with qtbot.assertNotEmitted(button.clicked):
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert "QPushButton:disabled" in build_stylesheet(TOKENS)


@pytest.mark.parametrize("variant", list(Variant))
def test_button_takes_focus(qtbot: QtBot, variant: Variant) -> None:
    button = ActionButton("Save", variant)
    window = _shown(qtbot, button)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    button.setFocus()
    assert button.hasFocus()


def test_confirm_button_is_a_danger_button(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    qtbot.addWidget(button)
    assert button.variant is Variant.DANGER
    assert button.property("variant") == "danger"


def test_first_click_arms_without_emitting(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    window = _shown(qtbot, button)
    assert window.isVisible()
    with qtbot.assertNotEmitted(button.confirmed):
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert button.armed
    assert button.text() == CONFIRM


def test_second_click_emits_once_and_disarms(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    window = _shown(qtbot, button)
    assert window.isVisible()
    hits: list[int] = []
    button.confirmed.connect(lambda: hits.append(1))
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert hits == [1]
    assert not button.armed
    assert button.text() == "Delete"


def test_click_after_a_fired_confirmation_arms_again(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    window = _shown(qtbot, button)
    assert window.isVisible()
    hits: list[int] = []
    button.confirmed.connect(lambda: hits.append(1))
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert hits == [1]
    assert button.armed


def test_timeout_disarms_with_a_fake_timer(qtbot: QtBot) -> None:
    timers: list[QTimer] = []

    def factory() -> QTimer:
        timer = QTimer()
        timers.append(timer)
        return timer

    button = ConfirmButton("Delete", confirm_text=CONFIRM, timer_factory=factory)
    window = _shown(qtbot, button)
    assert window.isVisible()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert timers[0].isSingleShot()
    assert timers[0].interval() == 4000
    assert timers[0].isActive()
    timers[0].timeout.emit()
    assert not button.armed
    assert button.text() == "Delete"


def test_timeout_disarms_then_a_click_arms_again(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM, timeout_ms=30)
    window = _shown(qtbot, button)
    assert window.isVisible()
    hits: list[int] = []
    button.confirmed.connect(lambda: hits.append(1))
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not button.armed, timeout=2000)
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert button.armed
    assert hits == []


def test_escape_disarms_without_emitting(qtbot: QtBot) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    window = _shown(qtbot, button)
    assert window.isVisible()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    with qtbot.assertNotEmitted(button.confirmed):
        qtbot.keyClick(button, Qt.Key.Key_Escape)
    assert not button.armed
    assert button.text() == "Delete"


def test_focus_leaving_disarms(qtbot: QtBot, window: QWidget) -> None:
    button = ConfirmButton("Delete", confirm_text=CONFIRM)
    other = QLineEdit()
    layout = QVBoxLayout(window)
    layout.addWidget(button)
    layout.addWidget(other)
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    button.setFocus()
    qtbot.waitUntil(button.hasFocus, timeout=2000)
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert button.armed
    other.setFocus()
    qtbot.waitUntil(lambda: not button.armed, timeout=2000)
    assert button.text() == "Delete"
