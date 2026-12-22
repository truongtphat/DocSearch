"""The look faults of the M14-T20 screenshot review, each checked on pixels, geometry or text.

Every test fails on the look that was reported: the date boxes' 3-D corner, the missing tick, the
broken tab frame, the clipped and stretched preview toolbar, the doubled arrows, the black rule of
the grid of the log table, the English "Cancel" in Vietnamese and the chip on the
snippet line. The shared pixel helpers are in ``tests/gui/look_pixels.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QDateEdit,
    QDialogButtonBox,
    QLabel,
    QMenu,
    QPushButton,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
)
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import load_catalog
from docsearch.gui.object_names import (
    PREVIEW_NEXT_PAGE,
    PREVIEW_PREV_PAGE,
)
from docsearch.gui.theme import TOKENS
from docsearch.gui.theme.tokens import Tokens
from docsearch.gui.viewmodels.agents_vm import AgentWarning
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.agent_warning_dialog import AgentWarningDialog
from docsearch.gui.views.log_table import LogTableModel, LogTableView
from docsearch.gui.views.preview_toolbar import PreviewToolbar
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.gui.widgets.card_paint import card_row_height, chip_band
from docsearch.gui.widgets.own_mark import mark_own_glyph
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.row_paint import PADDING_Y, line_height
from tests.gui.look_pixels import (
    hex_at,
    image_of,
    near_spots,
    off_colour,
    page_host,
    same_colour,
    spots_of,
)
from tests.gui.search_fakes import sync_runner
from tests.gui.test_actions import FakeCopies, Rig
from tests.gui.test_preview_toolbar import FakePreview, _hit

pytestmark = pytest.mark.gui

ARROW_MIN_PIXELS = 4
NARROW_PANE_PX = 360  # the narrowest preview pane the toolbar is shown in
ROW_GAP_RANGE = (2, 4)  # the clear space between a result's chips and its snippet line


def _rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path, copies=FakeCopies({}), active=None, shell=None)


def _menu_of(button: QPushButton | QToolButton) -> QMenu:
    menu = button.menu()
    assert menu is not None
    return menu


# --- item 1: the date boxes have the drop-down of the combo boxes -------------------------------
def test_a_date_box_has_no_frame_corner_and_shows_its_arrow(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    host = page_host(200, 60)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(20, 10, 20, 10)
    box = QDateEdit(host)
    box.setCalendarPopup(True)  # as the app sets it: the drop-down is the calendar (M14-T20)
    box.setFixedSize(160, 34)
    layout.addWidget(box)
    host.show()
    qtbot.waitExposed(host)
    image = image_of(box)
    width, height = box.width(), box.height()
    assert same_colour(hex_at(image, width - 2, height // 2), theme_tokens.card)
    assert same_colour(hex_at(image, width // 2, height - 2), theme_tokens.card)
    arrow = off_colour(image, theme_tokens.card, (width - 26, 6, width - 4, height - 6))
    assert arrow > ARROW_MIN_PIXELS


# --- item 2: a checked box shows a tick; a disabled checked box is still different -------------
def test_a_checked_box_shows_a_tick_on_the_accent(qtbot: QtBot, theme_tokens: Tokens) -> None:
    box = QCheckBox()
    box.setChecked(True)
    box.show()
    qtbot.waitExposed(box)
    image = image_of(box)
    fill = spots_of(image, theme_tokens.primary)
    assert fill, "a checked box is not filled with the accent"
    left = min(x for x, _ in fill)
    right = max(x for x, _ in fill)
    top = min(y for _, y in fill)
    bottom = max(y for _, y in fill)
    tick = [
        (x, y)
        for x, y in near_spots(image, theme_tokens.primary_text)
        if left < x < right and top < y < bottom
    ]
    assert len(tick) > ARROW_MIN_PIXELS, "no tick inside the checked box"


def test_a_checked_disabled_box_differs_from_an_unchecked_one(
    qtbot: QtBot, theme_tokens: Tokens
) -> None:
    shots = []
    for is_checked in (False, True):
        box = QCheckBox()
        box.setEnabled(False)
        box.setChecked(is_checked)
        box.show()
        qtbot.waitExposed(box)
        shots.append(image_of(box))
    unchecked, checked = shots
    assert near_spots(unchecked, theme_tokens.disabled_text) == []
    assert len(near_spots(checked, theme_tokens.disabled_text)) > ARROW_MIN_PIXELS
    # The checked box is filled with the border colour; the unchecked one only has its outline.
    assert len(spots_of(checked, theme_tokens.border)) > 2 * len(
        spots_of(unchecked, theme_tokens.border)
    )


# --- item 3: the tab frame has square corners, no gaps --------------------------------------
def test_a_tab_pane_has_square_corners(qtbot: QtBot, theme_tokens: Tokens) -> None:
    tabs = QTabWidget()
    tabs.addTab(QLabel("Chung"), "Chung")
    tabs.addTab(QLabel("Thư mục"), "Thư mục")
    tabs.resize(240, 160)
    tabs.show()
    qtbot.waitExposed(tabs)
    image = image_of(tabs)
    width, height = tabs.width(), tabs.height()
    for x, y in ((0, height - 1), (width - 1, height - 1)):
        assert same_colour(hex_at(image, x, y), theme_tokens.border), (x, y)


# --- item 4: the preview toolbar keeps its buttons whole, groups compact, no empty band ----
def _glyph_button(kind: type[QAbstractButton], *, with_menu: bool) -> QAbstractButton:
    """A ⋯ button of ``kind`` with or without a menu, the size of the result and footer buttons."""
    button = kind()
    button.setText("⋯")
    button.setFixedSize(40, 30)
    if with_menu:
        mark_own_glyph(button)  # as every button with its own mark does in the app
        menu = QMenu(button)
        if isinstance(button, QToolButton):
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)  # as the app uses it
            button.setMenu(menu)
        elif isinstance(button, QPushButton):
            button.setMenu(menu)
    return button


def _shown_preview(qtbot: QtBot, tmp_path: Path, code: str) -> PreviewWidget:
    """A preview of 700 x 500 px with one page shown, in the given language."""
    catalog = load_catalog()
    catalog.set_language(code)
    rig = _rig(tmp_path)
    vm = PreviewViewModel(service=FakePreview(), runner=sync_runner)
    widget = PreviewWidget(vm, catalog, actions=rig.model)
    qtbot.addWidget(widget)
    widget.resize(700, 500)
    widget.show()
    qtbot.waitExposed(widget)
    vm.show(_hit(), "hop dong")
    return widget


def test_the_page_group_is_compact_and_the_arrow_sits_next_to_its_label(
    qtbot: QtBot, tmp_path: Path
) -> None:
    widget = _shown_preview(qtbot, tmp_path, "en")
    prev_page = widget.findChild(ActionButton, PREVIEW_PREV_PAGE)
    next_page = widget.findChild(ActionButton, PREVIEW_NEXT_PAGE)
    assert prev_page is not None
    assert next_page is not None
    labels = [
        label
        for label in widget.findChildren(QLabel)
        if prev_page.geometry().right() < label.geometry().left() < next_page.geometry().left()
    ]
    assert len(labels) == 1
    label = labels[0]
    assert label.text(), "the page label is empty"
    # The arrow glyph sits in the middle of its button, close to the label.
    glyph_x = next_page.geometry().center().x()
    assert glyph_x - label.geometry().right() <= TOKENS.padding + 6
    assert label.width() <= label.sizeHint().width() + 2


def test_the_preview_has_no_empty_band_between_the_toolbar_and_the_page(
    qtbot: QtBot, tmp_path: Path
) -> None:
    widget = _shown_preview(qtbot, tmp_path, "en")
    toolbar = widget.findChild(PreviewToolbar)
    stack = widget.findChild(QStackedWidget)
    assert toolbar is not None
    assert stack is not None
    empty_lines = [
        label
        for label in widget.findChildren(QLabel)
        if label.parentWidget() is widget and not label.text()
    ]
    assert all(label.isHidden() for label in empty_lines)
    gap = stack.geometry().top() - toolbar.geometry().bottom() - 1
    assert gap <= TOKENS.padding * 2


@pytest.mark.parametrize("kind", [QPushButton, QToolButton], ids=["push", "tool"])
def test_a_menu_button_draws_no_second_arrow(
    qtbot: QtBot, theme_tokens: Tokens, kind: type[QAbstractButton]
) -> None:
    """The strip where Qt's arrow sits right of the glyph matches a button without a menu."""
    host = page_host(60, 40)
    plain = _glyph_button(kind, with_menu=False)
    menu = _glyph_button(kind, with_menu=True)
    for widget in (plain, menu):
        widget.setParent(host)
        widget.move(4, 4)
    host.show()
    qtbot.waitExposed(host)
    plain_image = image_of(plain)
    menu_image = image_of(menu)
    width, height = plain.width(), plain.height()
    strip = (width - 10, height // 2 - 4, width - 3, height // 2 + 4)
    for x in range(strip[0], strip[2]):
        for y in range(strip[1], strip[3]):
            assert hex_at(menu_image, x, y) == hex_at(plain_image, x, y), (x, y)


def test_the_log_table_is_plain_with_no_grid(qtbot: QtBot) -> None:
    view = LogTableView(LogTableModel(load_catalog()))
    qtbot.addWidget(view)
    assert view.showGrid() is False
    assert view.property("plain") == "true"


# --- item 8: the warning dialog's Cancel follows the language ----------------------------------
@pytest.mark.parametrize(("code", "text"), [("vi", "Hủy"), ("en", "Cancel")])
def test_the_warning_dialog_cancel_button_follows_the_language(
    qtbot: QtBot, code: str, text: str
) -> None:
    catalog = load_catalog()
    catalog.set_language(code)
    dialog = AgentWarningDialog(AgentWarning.TEXT, catalog)
    qtbot.addWidget(dialog)
    buttons = dialog.findChild(QDialogButtonBox)
    assert buttons is not None
    cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    assert cancel is not None
    assert cancel.text() == text


# --- item 9: the page chips have a small gap above the snippet line, and fit their text -------
def test_the_result_chips_leave_a_gap_above_the_snippet_line() -> None:
    font = QFont()
    line = line_height(font)
    rect = QRect(0, 0, 400, card_row_height(font))
    top, height = chip_band(rect, font)
    snippet_top = rect.top() + PADDING_Y + 3 * line
    assert ROW_GAP_RANGE[0] <= snippet_top - (top + height) <= ROW_GAP_RANGE[1]
    assert height >= line  # a chip never cuts its text
