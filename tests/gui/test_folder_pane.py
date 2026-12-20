"""The folder pane of the search tab (M14-T09): the watched folders, one folder ticked at a time,
the lazy subfolders, the Advanced panel kept in sync, and the labels of the result rows."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.models import SearchHit
from docsearch.gui.widgets.result_delegate import HitDelegate
from tests.gui.folder_pane_support import (
    CONTRACTS,
    Harness,
    _config,
    _root_item,
    _text_of,
    _tick,
    _ticked,
    _tree,
)
from tests.gui.search_fakes import FakeSearchService, english_catalog, make_hit


@pytest.fixture
def base(tmp_path: Path) -> Path:
    return tmp_path


def test_watched_folders_are_listed_with_the_all_folders_item(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    config_file = _config(base, (papers,))
    harness = Harness(qtbot, config_file, FakeSearchService(), english_catalog())

    assert harness.pane.is_open is True
    assert harness.items() == {"": True, str(papers): False}


def test_subfolders_are_read_only_when_the_folder_expands(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    root_item = _root_item(harness)
    assert root_item.childCount() == 1  # the placeholder only

    harness.pane._on_expanded(root_item)

    names = [_text_of(root_item.child(index)) for index in range(root_item.childCount())]
    assert names == ["Archive", CONTRACTS]


def test_ticking_a_folder_searches_in_it_and_unticks_the_previous_one(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    harness.search.set_query("hop dong")
    contracts = papers / CONTRACTS
    harness.pane._on_expanded(_root_item(harness))

    _tick(harness, contracts, True)

    assert harness.search.folder == contracts
    assert harness.service.calls[-1].filters is not None
    assert harness.service.calls[-1].filters.folder == str(contracts)
    assert _ticked(harness) == [str(contracts)]


def test_ticking_another_folder_unticks_the_first(qtbot: QtBot, base: Path) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    harness.search.set_query("hop dong")
    harness.pane._on_expanded(_root_item(harness))
    _tick(harness, papers, True)

    _tick(harness, papers / "Archive", True)

    assert _ticked(harness) == [str(papers / "Archive")]
    assert harness.search.folder == papers / "Archive"


def test_unticking_the_ticked_folder_or_ticking_all_folders_clears_the_filter(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    harness.search.set_query("hop dong")
    _tick(harness, papers, True)

    _tick(harness, papers, False)
    assert harness.search.folder is None
    assert _ticked(harness) == [""]

    _tick(harness, papers, True)
    _tick(harness, None, True)
    assert harness.search.folder is None
    assert _ticked(harness) == [""]


def test_the_advanced_panel_folder_label_follows_the_pane_and_back(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    harness.search.set_query("hop dong")

    _tick(harness, papers, True)
    panel = harness.window.search_page.filters.panel
    assert str(papers) in panel.folder_label.text()

    harness.search.set_folder(None)
    assert str(papers) not in panel.folder_label.text()
    assert _ticked(harness) == [""]


def test_the_folder_label_of_a_result_is_relative_to_its_watched_folder(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    hit: SearchHit = make_hit(1)
    folder = papers / CONTRACTS / "2024"
    moved = _with_path(hit, folder / "report.pdf")

    label = harness.wiring.view_model.label(moved.file_path.parent)

    assert label.text == f"{CONTRACTS}\\2024"
    assert label.full == str(folder)


def _with_path(hit: SearchHit, path: Path) -> SearchHit:
    return replace(hit, file_path=path)


def test_result_rows_show_the_folder_relative_to_its_watched_folder(
    qtbot: QtBot, base: Path
) -> None:
    papers = _tree(base)
    harness = Harness(qtbot, _config(base, (papers,)), FakeSearchService(), english_catalog())
    hit = _with_path(make_hit(1), papers / CONTRACTS / "2024" / "report.pdf")
    delegate = harness.window.search_page._list.itemDelegate()
    assert isinstance(delegate, HitDelegate)

    text = delegate._folder_and_unit(hit)

    assert text.startswith(f"{CONTRACTS}\\2024")
    assert str(papers) not in text
    assert harness.wiring.view_model.label(papers / CONTRACTS / "2024").full == str(
        papers / CONTRACTS / "2024"
    )
