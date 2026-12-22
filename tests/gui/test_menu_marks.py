"""The ``⋯`` and ``▾`` buttons draw their own mark only once (M14-T20), checked on pixels.

Each of the five buttons that draw their own mark is rendered in both themes: its glyph is centred
within 2 px, so Qt's arrow does not pull it aside. A menu button without the mark keeps Qt's arrow.
The app's own fonts are loaded and used, as in the app: with the plain default family the glyph was
drawn or not depending on whether an earlier test had loaded the fonts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtGui import QAction, QFontDatabase, QImage
from PySide6.QtWidgets import QApplication, QMenu, QToolButton
from pytestqt.qtbot import QtBot

from docsearch.gui.object_names import FOLDER_MORE, HISTORY_BUTTON, PREVIEW_MORE
from docsearch.gui.theme import apply_theme_fonts, load_fonts
from docsearch.gui.theme.tokens import Tokens
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.folder_card import FolderCard
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.footer_menu import FooterMenu
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.results_menu import ResultsMenuButton
from tests.gui.look_pixels import image_of
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.search_header_support import FakeSaved, KindedService, make_page, make_search
from tests.gui.test_actions import FakeCopies, Rig
from tests.gui.test_folders_vm import FakeConfig, Harness
from tests.gui.test_preview_toolbar import FakePreview

pytestmark = pytest.mark.gui

CENTRE_TOLERANCE_PX = 2
INSET_PX = 3  # keeps the rounded corners and the 1 px frame out of the measurement
MIN_INDICATOR_PIXELS = 4


@pytest.fixture(autouse=True)
def app_fonts(theme_tokens: Tokens) -> Iterator[None]:
    """The bundled fonts in the current theme; ``theme_tokens`` puts the stylesheet back."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = app.font()
    apply_theme_fonts(app, load_fonts(QFontDatabase()), theme_tokens)
    yield
    app.setFont(font)


def _ink(image: QImage) -> list[tuple[int, int]]:
    """Pixels of the inner area that differ from the commonest colour there (the background)."""
    inner = [
        (x, y)
        for y in range(INSET_PX, image.height() - INSET_PX)
        for x in range(INSET_PX, image.width() - INSET_PX)
    ]
    background = Counter(image.pixelColor(x, y).name() for x, y in inner).most_common(1)[0][0]
    return [(x, y) for x, y in inner if image.pixelColor(x, y).name() != background]


def _centre_offset(widget: QToolButton | ActionButton) -> float:
    """How far the middle of the glyph's ink is from the middle of the button, in pixels."""
    ink = _ink(image_of(widget))
    assert ink, "no glyph is drawn"
    xs = [x for x, _ in ink]
    return abs((min(xs) + max(xs)) / 2 - (widget.width() - 1) / 2)


def _plain_twin(button: QToolButton | ActionButton) -> QToolButton | ActionButton:
    """A button with no menu, the same text and size: the glyph's own offset, before any room."""
    if isinstance(button, ActionButton):
        twin: QToolButton | ActionButton = ActionButton(variant=Variant.GHOST)
    else:
        twin = QToolButton()
    twin.setText(button.text())
    twin.setFixedSize(button.size())
    return twin


def _shown(qtbot: QtBot, widget: QToolButton | ActionButton) -> None:
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitExposed(widget)


def _results(qtbot: QtBot) -> QToolButton:
    button = ResultsMenuButton([QAction("Save")], english_catalog())
    _shown(qtbot, button)
    return button


def _footer(qtbot: QtBot) -> QToolButton:
    button = FooterMenu(english_catalog(), update=lambda: None)
    _shown(qtbot, button)
    return button


def _history(qtbot: QtBot) -> QToolButton:
    catalog = english_catalog()
    page = make_page(qtbot, make_search(KindedService(), catalog), catalog, saved=FakeSaved())
    button = page.findChild(QToolButton, HISTORY_BUTTON)
    assert button is not None
    return button


def _folder(qtbot: QtBot) -> QToolButton:
    catalog = english_catalog()
    harness = Harness(FakeConfig(()), catalog)
    card = FolderCard(harness.vm, catalog, on_archives=None, choose=None)
    qtbot.addWidget(card)
    card.show()
    qtbot.waitExposed(card)
    button = card.findChild(QToolButton, FOLDER_MORE)
    assert button is not None
    return button


def _preview(qtbot: QtBot, tmp_path: Path) -> ActionButton:
    catalog = english_catalog()
    rig = Rig(tmp_path, copies=FakeCopies({}), active=None, shell=None)
    vm = PreviewViewModel(service=FakePreview(), runner=sync_runner)
    widget = PreviewWidget(vm, catalog, actions=rig.model)
    qtbot.addWidget(widget)
    widget.resize(700, 500)
    widget.show()
    qtbot.waitExposed(widget)
    button = widget.findChild(ActionButton, PREVIEW_MORE)
    assert button is not None
    return button


@pytest.mark.parametrize("which", ["results", "footer", "history", "folder", "preview"])
def test_the_own_mark_is_centred(
    qtbot: QtBot, tmp_path: Path, theme_tokens: Tokens, which: str
) -> None:
    builders = {
        "results": lambda: _results(qtbot),
        "footer": lambda: _footer(qtbot),
        "history": lambda: _history(qtbot),
        "folder": lambda: _folder(qtbot),
        "preview": lambda: _preview(qtbot, tmp_path),
    }
    button = builders[which]()
    twin = _plain_twin(button)
    _shown(qtbot, twin)
    # The glyph's own offset (a font's side bearings) is the same with and without the room.
    difference = abs(_centre_offset(button) - _centre_offset(twin))
    assert difference <= CENTRE_TOLERANCE_PX, which


def test_a_menu_button_without_the_mark_keeps_qts_arrow(qtbot: QtBot, theme_tokens: Tokens) -> None:
    button = QToolButton()
    button.setText("⋯")
    button.setFixedSize(40, 30)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    button.setMenu(QMenu(button))
    _shown(qtbot, button)
    right_strip = [(x, y) for x, y in _ink(image_of(button)) if x >= button.width() - 3 - 9]
    assert len(right_strip) >= MIN_INDICATOR_PIXELS
