"""Focus rings drawn by the real widgets (M14-T12), checked on rendered pixels in both themes.

Each control is grabbed twice: at rest and with the keyboard focus. The ring colour (the
``focus_ring`` token) must appear only in the focused image, and the content inside the ring must
not move. The primary button has its own ring colour (the text colour), since its fill is the
colour of the other rings.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QStringListModel
from PySide6.QtGui import QColor, QImage, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsScene,
    QGraphicsView,
    QLineEdit,
    QListView,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import DARK_TOKENS, LIGHT_TOKENS
from docsearch.gui.theme.apply import apply_theme
from docsearch.gui.theme.tokens import Tokens

pytestmark = pytest.mark.gui

INSET_PX = 4  # the content inside the ring: its pixels must not move when the focus arrives
CONTROLS = (
    "primary",
    "button",
    "ghost",
    "chip",
    "page-chip",
    "tab",
    "check",
    "tool",
    "combo",
    "line-edit",
    "card-list",
    "page-view",
)
# Controls whose content changes with the focus on its own: a caret, a check box's own box, and
# a list that draws its current row when it has the focus.
NO_CONTENT_CHECK = {"line-edit", "check", "combo", "card-list"}


@pytest.fixture
def themed(qtbot: QtBot) -> Iterator[QApplication]:
    """The application with the Fusion style, palette and stylesheet; put back after the test."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    style = app.style().name()
    palette = QPalette(app.palette())
    font = app.font()
    sheet = app.styleSheet()
    yield app
    app.setStyleSheet(sheet)
    app.setPalette(palette)
    app.setFont(font)
    app.setStyle(style)


def _control(kind: str) -> tuple[QWidget, QWidget]:
    """The control and the frame that holds it (the card of the result list is a card frame)."""
    host = QFrame()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(16, 16, 16, 16)
    control: QWidget
    if kind in ("primary", "button", "ghost", "chip", "page-chip", "tab", "tool"):
        control = QToolButton() if kind == "tool" else QPushButton("Go")
        _style_button(control, kind)
    elif kind == "check":
        control = QCheckBox("Option")
    elif kind == "combo":
        control = QComboBox()
        control.addItems(["one", "two"])
    elif kind == "line-edit":
        control = QLineEdit("text")
    elif kind == "card-list":
        host.setProperty("card", "true")
        control = _list()
    else:
        control = QGraphicsView(QGraphicsScene())
    layout.addWidget(control)
    host.resize(240, 120)
    return control, host


def _style_button(button: QWidget, kind: str) -> None:
    if kind == "primary":
        button.setProperty("primary", "true")
    elif kind == "ghost":
        button.setProperty("variant", "ghost")
    elif kind in ("chip", "page-chip"):
        button.setProperty("role", kind)
        if isinstance(button, QPushButton):
            button.setCheckable(True)
    elif kind == "tab":
        button.setProperty("tab", "true")
        button.setProperty("current", "false")


def _list() -> QListView:
    view = QListView()
    view.setFrameShape(QFrame.Shape.NoFrame)
    model = QStringListModel(["first row", "second row"])
    view.setModel(model)
    return view


def _grab(host: QWidget, control: QWidget) -> QImage:
    """The control as drawn now, as an RGB image (the host is shown so that it is polished)."""
    return control.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def _ring_pixels(image: QImage, colour: str) -> int:
    rgb = QColor(colour).rgb() & 0xFFFFFF
    return sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixel(x, y) & 0xFFFFFF == rgb
    )


def _inside_ring(image: QImage, corner_px: int = 0) -> list[int]:
    """The pixels inside the ring; the four corner squares of side ``corner_px`` are left out.

    A round chip (M14-T20) has its corners outside its rounded ends, so the ring there is not
    compared; every other pixel is.
    """
    inset = INSET_PX
    return [
        image.pixel(x, y)
        for y in range(inset, image.height() - inset)
        for x in range(inset, image.width() - inset)
        if not _in_corner(x, y, image.width(), image.height(), corner_px)
    ]


def _in_corner(x: int, y: int, width: int, height: int, side: int) -> bool:
    """True for a pixel in one of the four corner squares of side ``side`` (none when 0)."""
    return side > 0 and (x < side or x >= width - side) and (y < side or y >= height - side)


def _show_and_focus(qtbot: QtBot, host: QWidget, control: QWidget) -> None:
    host.show()
    qtbot.waitExposed(host)
    host.activateWindow()
    control.setFocus()
    qtbot.waitUntil(control.hasFocus, timeout=3000)


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
@pytest.mark.parametrize("kind", CONTROLS)
def test_the_ring_colour_shows_only_when_the_control_has_the_focus(
    qtbot: QtBot, themed: QApplication, tokens: Tokens, kind: str
) -> None:
    apply_theme(themed, tokens)
    control, host = _control(kind)
    host.show()
    qtbot.waitExposed(host)
    at_rest = _grab(host, control)

    _show_and_focus(qtbot, host, control)
    focused = _grab(host, control)

    colour = _ring_colour(kind, tokens)
    assert _ring_pixels(at_rest, colour) == 0, kind
    assert _ring_pixels(focused, colour) > 0, kind
    if kind == "primary":  # the ring runs round the edge: the outermost column carries it
        edge = QColor(colour).rgb() & 0xFFFFFF
        assert focused.pixel(0, focused.height() // 2) & 0xFFFFFF == edge
        assert at_rest.pixel(0, at_rest.height() // 2) & 0xFFFFFF != edge


def _ring_colour(kind: str, tokens: Tokens) -> str:
    """The ring colour of a control: the text colour on a filled primary button, else the ring."""
    return tokens.text if kind == "primary" else tokens.focus_ring


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
@pytest.mark.parametrize("kind", sorted(set(CONTROLS) - NO_CONTENT_CHECK))
def test_the_content_inside_the_ring_does_not_move(
    qtbot: QtBot, themed: QApplication, tokens: Tokens, kind: str
) -> None:
    apply_theme(themed, tokens)
    control, host = _control(kind)
    host.show()
    qtbot.waitExposed(host)
    corner = tokens.chip_height // 2 if kind == "chip" else 0  # the round chip's corners
    at_rest = _inside_ring(_grab(host, control), corner)

    _show_and_focus(qtbot, host, control)
    focused = _inside_ring(_grab(host, control), corner)

    assert focused == at_rest, kind


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
def test_a_checked_chip_shows_the_ring_when_focused(
    qtbot: QtBot, themed: QApplication, tokens: Tokens
) -> None:
    """A checked chip is drawn with the accent border at rest, so the ring is compared by count."""
    apply_theme(themed, tokens)
    control, host = _control("chip")
    assert isinstance(control, QPushButton)
    control.setChecked(True)
    host.show()
    qtbot.waitExposed(host)
    at_rest = _ring_pixels(_grab(host, control), tokens.focus_ring)

    _show_and_focus(qtbot, host, control)
    focused = _ring_pixels(_grab(host, control), tokens.focus_ring)

    assert focused > at_rest  # the ring adds pixels; it is the only colour added in dark mode


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
def test_a_list_outside_a_card_has_a_1_px_frame_at_rest_and_the_ring_when_focused(
    qtbot: QtBot, themed: QApplication, tokens: Tokens
) -> None:
    """At rest the frame is 1 px of the border colour; focused, the ring is 2 px and the viewport
    of the list (its content) has not moved."""
    apply_theme(themed, tokens)
    view = _list()
    host = QFrame()
    QVBoxLayout(host).addWidget(view)
    host.resize(240, 120)
    host.show()
    qtbot.waitExposed(host)
    at_rest = _grab(host, view)
    rest_viewport = view.viewport().geometry()
    middle = at_rest.height() // 2
    border = QColor(tokens.border).rgb() & 0xFFFFFF
    assert at_rest.pixel(0, middle) & 0xFFFFFF == border
    assert at_rest.pixel(1, middle) & 0xFFFFFF != border

    _show_and_focus(qtbot, host, view)
    focused = _grab(host, view)
    ring = QColor(tokens.focus_ring).rgb() & 0xFFFFFF

    assert focused.pixel(0, middle) & 0xFFFFFF == ring
    assert focused.pixel(1, middle) & 0xFFFFFF == ring
    assert focused.pixel(2, middle) & 0xFFFFFF != ring
    assert view.viewport().geometry() == rest_viewport


@pytest.mark.parametrize("tokens", [LIGHT_TOKENS, DARK_TOKENS], ids=["light", "dark"])
def test_a_tool_button_keeps_its_frame_and_leaves_room_for_the_menu_arrow(
    qtbot: QtBot, themed: QApplication, tokens: Tokens
) -> None:
    """At rest the frame is drawn (it was lost once); with a menu the glyph moves clear of the
    arrow: the button is wider than the same button without one."""
    apply_theme(themed, tokens)
    plain, plain_host = _control("tool")
    menu, menu_host = _control("tool")
    assert isinstance(plain, QToolButton)
    assert isinstance(menu, QToolButton)
    menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    for button, host in ((plain, plain_host), (menu, menu_host)):
        button.setText("?")
        qtbot.addWidget(host)
        host.show()
        qtbot.waitExposed(host)

    image = _grab(plain_host, plain)
    middle_x, middle_y = image.width() // 2, image.height() // 2
    right, bottom = image.width() - 1, image.height() - 1

    # The middle of each side: the corners are round, and their size depends on the font.
    for x, y in ((middle_x, 0), (middle_x, bottom), (0, middle_y), (right, middle_y)):
        assert image.pixelColor(x, y).name() == QColor(tokens.border).name(), (x, y)
    assert menu.sizeHint().width() >= plain.sizeHint().width() + 10
