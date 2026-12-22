"""The preview's share of the search page at 1366x768 (M14-T26, step 2).

With the folder pane folded the row is the results card and the preview card. The preview gets
about 60 % of the row, and the results stay at least 420 px wide. The folders are synthetic.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QSplitter
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings
from docsearch.gui.folder_pane_build import build_folder_pane
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.folder_pane_support import _config, _tree
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_preview_pane import RecordingPreview

pytestmark = pytest.mark.gui

SCREEN_PX = (1366, 768)
PREVIEW_SHARE = (0.55, 0.65)  # "about 60 %" of the row
MIN_RESULTS_PX = 420


def _no_launch(args: object) -> None:
    raise AssertionError(f"the window must not start the indexer: {args!r}")


def _window(qtbot: QtBot, base: Path, catalog: Catalog) -> MainWindow:
    config_file = _config(base, (_tree(base),), folder_pane_open=False)
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    wiring = build_folder_pane(search, load_settings(config_file), config_file)
    preview = PreviewViewModel(service=RecordingPreview(), runner=sync_runner)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, preview=preview, folder_pane=wiring)
    qtbot.addWidget(window)
    return window


def test_at_1366_px_with_the_folder_pane_folded_the_preview_has_about_sixty_percent(
    qtbot: QtBot, tmp_path: Path
) -> None:
    window = _window(qtbot, tmp_path, english_catalog())
    window.resize(*SCREEN_PX)
    window.show()
    qtbot.waitExposed(window)
    folder_pane = window.search_page._folder_view
    assert folder_pane is not None
    folder_pane.set_open(False)
    splitter = window.search_page.findChild(QSplitter)
    assert splitter is not None

    _folder, results, preview = splitter.sizes()
    row = sum(splitter.sizes())
    low, high = PREVIEW_SHARE

    assert low <= preview / row <= high
    assert results >= MIN_RESULTS_PX
