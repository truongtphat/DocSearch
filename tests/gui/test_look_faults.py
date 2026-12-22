"""Known visual faults of the controls, checked on rendered pixels in both themes (M14-T20).

Each test renders one control with the real stylesheet and checks the pixels or the geometry that
the fault broke: the rounded ends of the pills and chips, the round footer dot, the drop-down's
frame and arrow, a number box next to a text box, and the frame of a tab pane.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
)
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import (
    active_tokens,
)
from docsearch.gui.theme.tokens import Tokens
from docsearch.gui.widgets.chips import FilterChip
from docsearch.gui.widgets.pill import StatusDot, StatusPill, Tone
from tests.gui.look_pixels import hex_at, image_of, off_colour, page_host, same_colour, spots_of

pytestmark = pytest.mark.gui

ARROW_MIN_PIXELS = 4  # a chevron of 10 x 6 px has more than this many pixels off the card colour
RING_CONTENT_INSET_PX = 4


def test_pills_and_chips_have_rounded_ends(qtbot: QtBot, theme_tokens: Tokens) -> None:
    host = page_host(260, 80)
    layout = QHBoxLayout(host)
    layout.setContentsMargins(20, 20, 20, 20)
    pill = StatusPill("Ngoại tuyến", Tone.SUCCESS, host)
    chip = FilterChip("PDF (3)", parent=host)
    layout.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
    layout.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
    host.show()
    qtbot.waitExposed(host)
    image = image_of(host)
    for widget in (pill, chip):
        corner = widget.geometry().topLeft()
        # A square corner would paint the border colour here; a round end shows the page.
        assert same_colour(hex_at(image, corner.x(), corner.y()), theme_tokens.page), type(
            widget
        ).__name__
    assert pill.height() == pill.sizeHint().height()


def test_the_footer_dot_is_a_round_disc_centred_on_the_line(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    host = page_host(60, 40)
    layout = QHBoxLayout(host)
    layout.setContentsMargins(10, 0, 10, 0)
    dot = StatusDot(Tone.DANGER, host)
    layout.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
    host.show()
    qtbot.waitExposed(host)
    image = image_of(host)
    spots = spots_of(image, theme_tokens.danger)
    assert spots, "the dot is not painted in the danger colour"
    xs = [x for x, _ in spots]
    ys = [y for _, y in spots]
    width = max(xs) - min(xs) + 1
    height = max(ys) - min(ys) + 1
    assert abs(width - height) <= 1  # anti-aliased edges differ by a pixel per platform
    assert abs(width - theme_tokens.dot_diameter_px) <= 2
    assert abs((min(ys) + max(ys)) / 2 - (host.height() - 1) / 2) <= 1
    # A round dot leaves its bounding box's corner to the background.
    assert not same_colour(hex_at(image, min(xs), min(ys)), theme_tokens.danger)


def test_a_drop_down_has_no_frame_corner_and_shows_its_arrow(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    host = page_host(200, 60)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(20, 10, 20, 10)
    combo = QComboBox(host)
    combo.addItems(["Tất cả", "PDF"])
    combo.setFixedSize(160, 34)
    layout.addWidget(combo)
    host.show()
    qtbot.waitExposed(host)
    image = image_of(combo)
    width, height = combo.width(), combo.height()
    # The inner edge of the drop-down: a 3-D corner would be grey here, the card colour is right.
    assert same_colour(hex_at(image, width - 2, height // 2), theme_tokens.card)
    assert same_colour(hex_at(image, width // 2, height - 2), theme_tokens.card)
    arrow = off_colour(image, theme_tokens.card, (width - 26, 6, width - 4, height - 6))
    assert arrow > ARROW_MIN_PIXELS


def test_a_number_box_has_the_border_arrows_and_focus_ring_of_a_text_box(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    host = page_host(200, 120)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(10, 10, 10, 10)
    line = QLineEdit("300", host)
    spin = QSpinBox(host)
    spin.setRange(1, 10)
    spin.setValue(3)
    layout.addWidget(line)
    layout.addWidget(spin)
    host.show()
    qtbot.waitExposed(host)
    assert abs(spin.height() - line.height()) <= 1
    spin_image = image_of(spin)
    width, height = spin.width(), spin.height()
    assert same_colour(hex_at(spin_image, width // 2, 0), theme_tokens.border)
    assert same_colour(hex_at(image_of(line), line.width() // 2, 0), theme_tokens.border)
    up = off_colour(spin_image, theme_tokens.card, (width - 16, 2, width - 3, height // 2 - 2))
    down = off_colour(
        spin_image, theme_tokens.card, (width - 16, height // 2 + 2, width - 3, height - 3)
    )
    assert up > ARROW_MIN_PIXELS
    assert down > ARROW_MIN_PIXELS
    spin.stepUp()
    assert spin.value() == 4
    spin.stepDown()
    assert spin.value() == 3

    at_rest = spots_of(spin_image, theme_tokens.focus_ring)
    host.activateWindow()
    spin.setFocus()
    qtbot.waitUntil(spin.hasFocus, timeout=3000)
    focused = spots_of(image_of(spin), theme_tokens.focus_ring)
    assert not at_rest
    assert focused


def test_a_tab_pane_is_framed_in_the_border_colour(qtbot: QtBot, theme_tokens: Tokens) -> None:
    tabs = QTabWidget()
    tabs.addTab(QLabel("Chung"), "Chung")
    tabs.addTab(QLabel("Thư mục"), "Thư mục")
    tabs.resize(240, 160)
    tabs.show()
    qtbot.waitExposed(tabs)
    image = image_of(tabs)
    width, height = tabs.width(), tabs.height()
    assert active_tokens() is not None
    assert same_colour(hex_at(image, width // 2, height - 1), theme_tokens.border)
    assert same_colour(hex_at(image, 0, height // 2), theme_tokens.border)
