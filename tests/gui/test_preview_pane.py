"""Search window with the preview pane (M5-T04): selecting a result previews its unit.

Paths and hits come from the shared fakes (fictional ``Contracts/file-N.pdf``).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.preview import PagePreview
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, english_catalog, sync_runner

pytestmark = pytest.mark.gui


class RecordingPreview:
    """Records the units asked for; returns an empty text unit."""

    def __init__(self) -> None:
        self.asked: list[tuple[Path, int]] = []

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        self.asked.append((file_path, unit_number))
        return PagePreview(image_png=None, text="", highlights=(), match_count=0, unit_count=1)

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return ()

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _window(qtbot: QtBot, preview: PreviewViewModel | None) -> MainWindow:
    catalog = english_catalog()
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=lambda args: None,
        state=lambda: DaemonState.STOPPED,
        stop=lambda: None,
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, preview=preview)
    qtbot.addWidget(window)
    window.show()
    search.set_query("hop")
    search.run()
    return window


def test_selecting_a_result_previews_its_unit(qtbot: QtBot) -> None:
    recorder = RecordingPreview()
    preview = PreviewViewModel(service=recorder, runner=sync_runner)
    window = _window(qtbot, preview)
    first = window.search_page._list_model.index(0, 0)
    window.search_page._list.setCurrentIndex(first)
    hit = window.search_page._list_model.hit_at(0)
    assert hit is not None
    assert recorder.asked == [(hit.file_path, hit.unit_number)]
    assert preview.file == hit.file_path


def test_window_without_a_preview_has_no_preview_pane(qtbot: QtBot) -> None:
    window = _window(qtbot, None)
    assert window.search_page._preview is None
    window.search_page._list.setCurrentIndex(window.search_page._list_model.index(0, 0))
    assert window.search_page._list.isVisible()
