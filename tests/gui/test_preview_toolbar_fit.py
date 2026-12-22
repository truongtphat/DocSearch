"""The action row of the preview toolbar: whole labels, or "Copy text" in the ⋯ menu (M14-T20)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.object_names import PREVIEW_BUTTON_NAMES, PREVIEW_COPY_TEXT, PREVIEW_OPEN_PAGE
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.preview_toolbar import PreviewToolbar
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.gui.widgets.preview import PreviewWidget
from tests.gui.search_fakes import sync_runner
from tests.gui.test_actions import FakeCopies, Rig
from tests.gui.test_preview_toolbar import FakePreview

pytestmark = pytest.mark.gui

NARROW_PANE_PX = 360  # the narrowest preview pane the toolbar is shown in
ACTION_NAMES = PREVIEW_BUTTON_NAMES[-4:]  # open page, open folder, copy text, more


def _preview(qtbot: QtBot, tmp_path: Path, catalog: Catalog) -> PreviewWidget:
    rig = Rig(tmp_path, copies=FakeCopies({}), active=None, shell=None)
    widget = PreviewWidget(
        PreviewViewModel(service=FakePreview(), runner=sync_runner), catalog, actions=rig.model
    )
    qtbot.addWidget(widget)
    return widget


def _button(widget: PreviewWidget, name: str) -> ActionButton:
    button = widget.findChild(ActionButton, name)
    assert button is not None, name
    return button


def _copy_is_in_the_menu(widget: PreviewWidget, catalog: Catalog) -> bool:
    menu = _button(widget, ACTION_NAMES[-1]).menu()
    assert menu is not None
    return menu.actions()[0].text() == catalog.t("preview.copy_text")


def _row_width(widget: PreviewWidget) -> int:
    """The width the four action buttons need in the language shown."""
    hints = sum(_button(widget, name).sizeHint().width() for name in ACTION_NAMES)
    return hints + (TOKENS.padding // 2) * (len(ACTION_NAMES) - 1)


@pytest.mark.parametrize("code", ["vi", "en"])
def test_the_open_button_is_never_narrower_than_its_text(
    qtbot: QtBot, tmp_path: Path, code: str
) -> None:
    catalog = load_catalog()
    catalog.set_language(code)
    widget = _preview(qtbot, tmp_path, catalog)
    font = QFont(widget.font())
    font.setPointSizeF(font.pointSizeF() * 1.5)  # the 150 % scale, as the screenshots show it
    widget.setFont(font)
    widget.resize(NARROW_PANE_PX, 500)
    widget.show()
    qtbot.waitExposed(widget)
    open_button = widget.findChild(QPushButton, PREVIEW_OPEN_PAGE)
    assert open_button is not None
    assert open_button.isVisible()
    assert open_button.width() >= open_button.sizeHint().width()
    copy_button = _button(widget, PREVIEW_COPY_TEXT)
    if copy_button.isVisible():
        assert copy_button.width() >= copy_button.sizeHint().width()
    else:  # too narrow: "Copy text" is the first entry of the ⋯ menu, with the same action
        assert _copy_is_in_the_menu(widget, catalog)


def test_a_language_change_fits_the_row_again(qtbot: QtBot, tmp_path: Path) -> None:
    """The labels differ in length: the row is fitted again although the pane keeps its width."""
    catalog = load_catalog()
    widget = _preview(qtbot, tmp_path, catalog)
    widget.resize(900, 500)
    widget.show()
    qtbot.waitExposed(widget)
    needs: dict[str, int] = {}
    for code in ("vi", "en"):
        catalog.set_language(code)
        needs[code] = _row_width(widget)
    short, long = sorted(needs, key=lambda code: needs[code])
    assert needs[short] < needs[long]
    toolbar = widget.findChild(PreviewToolbar)
    assert toolbar is not None
    margins = widget.width() - toolbar.width()
    catalog.set_language(short)
    widget.resize(needs[short] + margins, 500)
    copy_button = _button(widget, PREVIEW_COPY_TEXT)
    qtbot.waitUntil(lambda: toolbar.width() == needs[short])
    assert copy_button.isVisible()

    catalog.set_language(long)
    assert not copy_button.isVisible()
    assert _copy_is_in_the_menu(widget, catalog)

    catalog.set_language(short)
    assert copy_button.isVisible()
    assert not _copy_is_in_the_menu(widget, catalog)
