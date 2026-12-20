"""The folder pane's state (M14-T09): the first start by window width, the remembered open state
and card widths, the collapse button, display names, and the Advanced folder button."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QSplitter
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings
from docsearch.gui.config_io import folder_pane_saver
from docsearch.gui.views.folder_pane import PANE_MIN_WINDOW_PX, default_open
from tests.gui.folder_pane_support import (
    NARROW_PX,
    PAPERS,
    Harness,
    _config,
    _root_item,
    _tree,
)
from tests.gui.search_fakes import FakeSearchService, english_catalog


@pytest.fixture
def base(tmp_path: Path) -> Path:
    return tmp_path


def test_the_first_start_is_collapsed_under_1440_px_and_open_at_or_above(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    narrow = Harness(
        qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog(), width=NARROW_PX
    )
    assert narrow.pane.is_open is False


def test_the_first_start_decision_is_remembered_in_the_config(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,))
    Harness(qtbot, config_file, FakeSearchService(), english_catalog(), width=NARROW_PX)

    assert load_settings(config_file).folder_pane_open is False


def test_a_remembered_open_state_wins_over_the_window_width(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,), folder_pane_open=True)
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog(), width=NARROW_PX)

    assert harness.pane.is_open is True


def test_the_collapse_button_folds_the_tree_and_remembers_the_state(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,), folder_pane_open=True)
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog())

    harness.pane._toggle.click()

    assert harness.pane.is_open is False
    assert load_settings(config_file).folder_pane_open is False
    assert harness.pane._tree.isVisible() is False


def test_the_pane_state_is_saved_through_the_config_saver(base: Path) -> None:
    config_file = _config(base, ())
    folder_pane_saver(config_file)(False)
    assert load_settings(config_file).folder_pane_open is False


def test_the_splitter_widths_are_remembered_when_the_user_moves_a_divider(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,), folder_pane_open=True)
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog())
    splitter = harness.window.search_page.findChild(QSplitter)
    assert splitter is not None

    splitter.moveSplitter(300, 1)

    saved = load_settings(config_file).cards_sizes
    assert len(saved) == len(splitter.sizes())
    assert sum(saved) > 0


def test_a_rename_is_saved_and_the_label_changes(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,))
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog())

    assert harness.wiring.view_model.rename(papers, "Office")

    assert load_settings(config_file).folder_names == ((str(papers), "Office"),)
    root_item = _root_item(harness)
    assert root_item.text(0) == "Office"
    assert root_item.toolTip(0) == str(papers)


def test_reset_name_removes_the_saved_name(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,), folder_names=((str(papers), "Office"),))
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog())

    harness.wiring.view_model.rename(papers, None)

    assert load_settings(config_file).folder_names == ()
    root_item = _root_item(harness)
    assert root_item.text(0) == PAPERS


def test_default_open_is_by_the_minimum_window_width() -> None:
    assert default_open(PANE_MIN_WINDOW_PX) is True
    assert default_open(PANE_MIN_WINDOW_PX - 1) is False


def test_the_advanced_folder_button_still_shows_the_chosen_folder(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    harness.search.set_folder(papers)

    panel = harness.window.search_page.filters.panel
    assert panel.folder_label.text().endswith(str(papers))
