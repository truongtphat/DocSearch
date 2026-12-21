"""The folder pane collapsed to a slim strip (M14-T09 follow-up, M14-T11 fix round 3).

A collapsed pane keeps only its toggle, a glyph with the words as tooltip and accessible name; an
open pane is as wide as before. The folders are synthetic (``Papers``).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QToolButton
from pytestqt.qtbot import QtBot

from tests.gui.folder_pane_support import WIDE_PX, Harness, _config, _tree
from tests.gui.search_fakes import FakeSearchService, english_catalog

pytestmark = pytest.mark.gui

STRIP_LIMIT_PX = 80


def _harness(qtbot: QtBot, base: Path, *, is_open: bool) -> Harness:
    papers = _tree(base)
    config_file = _config(base, (papers,), folder_pane_open=is_open)
    return Harness(qtbot, config_file, FakeSearchService(), english_catalog(), width=WIDE_PX)


def test_a_collapsed_folder_pane_is_a_slim_strip(qtbot: QtBot, tmp_path: Path) -> None:
    harness = _harness(qtbot, tmp_path, is_open=False)
    assert harness.pane.is_open is False
    assert harness.pane.maximumWidth() < STRIP_LIMIT_PX


def test_an_open_folder_pane_is_not_a_strip(qtbot: QtBot, tmp_path: Path) -> None:
    harness = _harness(qtbot, tmp_path, is_open=True)
    assert harness.pane.is_open is True
    assert harness.pane.maximumWidth() >= STRIP_LIMIT_PX


def test_the_strip_toggle_is_a_glyph_with_the_words_as_tooltip(
    qtbot: QtBot, tmp_path: Path
) -> None:
    harness = _harness(qtbot, tmp_path, is_open=False)
    toggle = harness.pane._toggle
    assert isinstance(toggle, QToolButton)
    assert toggle.text() == "\u203a"
    assert toggle.toolTip() == english_catalog().t("folders.expand")
    assert toggle.accessibleName() == english_catalog().t("folders.expand")
    assert harness.pane._title.isHidden()
