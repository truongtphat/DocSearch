"""Shared helpers of the folder pane tests (M14-T09): a shown main window with the pane, a config
file with the watched folders, and the row helpers. Folder names are fictional."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidgetItem
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.gui.folder_pane_build import build_folder_pane
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneWiring
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.folder_pane import PANE_MIN_WINDOW_PX, FolderPane
from docsearch.gui.views.folder_pane_tree import folder_of, iter_items
from docsearch.gui.views.main_window import MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, sync_runner

TODAY = date(2024, 6, 15)
PAPERS = "Papers"
CONTRACTS = "Hợp đồng"
WIDE_PX = PANE_MIN_WINDOW_PX + 160
NARROW_PX = PANE_MIN_WINDOW_PX - 240


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _tree(base: Path) -> Path:
    """Watched folder ``Papers`` with two subfolders and one below them."""
    papers = base / PAPERS
    (papers / CONTRACTS / "2024").mkdir(parents=True)
    (papers / "Archive").mkdir()
    (papers / "note.txt").write_text("not a folder", encoding="utf-8")
    return papers


class Harness:
    """A shown main window with the folder pane, and the objects the tests look at."""

    def __init__(
        self,
        qtbot: QtBot,
        config_file: Path,
        service: FakeSearchService,
        catalog: Catalog,
        *,
        width: int = WIDE_PX,
    ) -> None:
        self.config_file = config_file
        self.service = service
        search = SearchViewModel(
            service=service,
            status=FakeStatusSource(),
            index_exists=lambda: True,
            catalog=catalog,
            runner=sync_runner,
            today=lambda: TODAY,
        )
        self.search = search
        self.wiring: FolderPaneWiring = build_folder_pane(
            search, load_settings(config_file), config_file
        )
        indexer = IndexerProcess(
            launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
        )
        shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
        self.window = MainWindow(search, shell, catalog, folder_pane=self.wiring)
        qtbot.addWidget(self.window)
        self.window.resize(width, 800)
        self.window.show()
        view = self.window.search_page._folder_view
        assert view is not None
        self.pane: FolderPane = view

    def items(self) -> dict[str, bool]:
        """Every checkable row by its folder path text ("" is "All folders"), with its state."""
        return {
            ("" if folder_of(item) is None else str(folder_of(item))): _is_checked(item)
            for item in iter_items(self.pane._tree)
            if _checkable(item)
        }


def _root_item(harness: Harness) -> QTreeWidgetItem:
    """The first watched folder's row (the "All folders" row is the first top-level row)."""
    item = harness.pane._tree.topLevelItem(1)
    assert item is not None
    return item


def _text_of(item: QTreeWidgetItem | None) -> str:
    assert item is not None
    return item.text(0)


def _checkable(item: QTreeWidgetItem) -> bool:
    return bool(item.flags() & Qt.ItemFlag.ItemIsUserCheckable)


def _is_checked(item: QTreeWidgetItem) -> bool:
    return item.checkState(0) == Qt.CheckState.Checked


def _config(
    base: Path,
    roots: tuple[Path, ...],
    *,
    folder_pane_open: bool | None = None,
    folder_names: tuple[tuple[str, str], ...] = (),
) -> Path:
    """A config file with the watched folders and the saved pane choices."""
    config_file = base / "config.toml"
    settings = replace(
        Settings(roots=roots), folder_pane_open=folder_pane_open, folder_names=folder_names
    )
    write_settings(settings, config_file)
    return config_file


def _ticked(harness: Harness) -> list[str]:
    return [key for key, checked in harness.items().items() if checked]


def _tick(harness: Harness, folder: Path | None, checked: bool) -> None:
    """Tick or untick a row the way the user does: the row's check state changes."""
    state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
    for item in iter_items(harness.pane._tree):
        if _checkable(item) and folder_of(item) == folder:
            item.setCheckState(0, state)
            return
    raise AssertionError(f"no row for {folder!r}")
