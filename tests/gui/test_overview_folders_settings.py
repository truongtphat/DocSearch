"""The Overview with its folder card, the night summary and the Settings tab (M14-T14).

A folder added on the Overview is saved through the Settings path, the Settings tab shows the new
list and saving it does not put the old list back, and dismissing the night summary on the
Overview hides it. The window runs offscreen over fakes; no file is read.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtWidgets import QCheckBox, QListWidget, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel, summary_text
from docsearch.gui.views.main_window import TAB_OVERVIEW, TAB_SETTINGS, MainWindow
from docsearch.gui.views.settings_panel import SettingsPanel
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from docsearch.services.summary import MorningSummary
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_folders_vm import FakeConfig, FakeFileOpener, FakeScan
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, Log

pytestmark = pytest.mark.gui


SUMMARY = MorningSummary(runs=1, new=3, changed=0, deleted=0, failed=0)


class _Summary:
    """The part of ``MorningSummaryService`` the banner uses: one pending summary."""

    def pending(self) -> MorningSummary | None:
        return SUMMARY

    def mark_seen(self) -> None:
        return None


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def first(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder one"
    folder.mkdir()
    return folder


@pytest.fixture
def second(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder two"
    folder.mkdir()
    return folder


class _Window:
    """The main window with the Overview, the folders and the Settings tab over fakes."""

    def __init__(self, qtbot: QtBot, catalog: Catalog, config: FakeConfig) -> None:
        self.log = Log()
        shell_view = ShellViewModel(
            status=StatusService(exists=lambda: False),
            indexer=IndexerProcess(
                launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
            ),
        )
        self.shell = shell_view
        self.folders = FoldersViewModel(
            reader=StatusService(exists=lambda: False),
            opener=FakeFileOpener(),
            scan=FakeScan(),
            settings=self._settings_vm(config, catalog),
            load=config.load,
            shell=shell_view,
        )
        self.summary = SummaryViewModel(_Summary(), runner=sync_runner)
        search = SearchViewModel(
            service=FakeSearchService(),
            status=FakeStatusSource(),
            index_exists=lambda: True,
            catalog=catalog,
            runner=sync_runner,
        )
        self.window = MainWindow(
            search,
            shell_view,
            catalog,
            overview=OverviewViewModel(shell_view),
            folders=self.folders,
            summary=self.summary,
            settings_factory=self._settings_vm(config, catalog),
        )
        qtbot.addWidget(self.window)
        self.summary.load()

    def _settings_vm(self, config: FakeConfig, catalog: Catalog) -> Callable[[], SettingsViewModel]:
        """A fresh settings view model on the config as it is now, as the container builds it."""
        return lambda: SettingsViewModel(
            base=config.load(),
            save=config.save,
            indexer=FakeIndexer(self.log),
            maintenance=FakeMaintenance(self.log),
            catalog=catalog,
            runner=sync_runner,
        )


def _no_launch(args: object) -> None:
    raise AssertionError(f"the Overview must not start the indexer: {args!r}")


def _panel_lists(window: MainWindow) -> list[list[str]]:
    """The text of every list box of the Settings panel that is up now."""
    panel = window.findChild(SettingsPanel)
    assert panel is not None
    return [
        [lst.item(row).text() for row in range(lst.count())]
        for lst in panel.findChildren(QListWidget)
    ]


def test_settings_show_a_folder_added_on_the_overview_and_keep_it(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first,))
    harness = _Window(qtbot, catalog, config)
    harness.window.open_settings("general")
    harness.window.show_tab(TAB_OVERVIEW)

    harness.folders.add(second)
    harness.window.open_settings("general")

    assert config.settings.roots == (first, second)
    assert [str(first), str(second)] in _panel_lists(harness.window)
    assert harness.window.current_tab() == TAB_SETTINGS


def test_saving_the_settings_after_a_folder_change_keeps_the_folder(
    qtbot: QtBot, catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first,))
    harness = _Window(qtbot, catalog, config)
    harness.window.open_settings("general")
    harness.window.show_tab(TAB_OVERVIEW)
    harness.folders.add(second)
    saves_before_save = config.saves

    harness.window.open_settings("general")
    panel = harness.window.findChild(SettingsPanel)
    assert panel is not None
    checkbox = panel.findChild(QCheckBox)
    assert checkbox is not None
    checkbox.click()
    save = [
        b
        for b in harness.window.findChildren(ActionButton)
        if b.text() == catalog.t("settings.save")
    ]
    save[0].click()

    assert config.saves == saves_before_save + 1
    assert config.settings.roots == (first, second)


def test_dismissing_the_night_summary_hides_the_banner_on_the_overview(
    qtbot: QtBot, catalog: Catalog, first: Path
) -> None:
    harness = _Window(qtbot, catalog, FakeConfig((first,)))
    banner = harness.window.findChild(SummaryBanner)
    assert banner is not None
    assert not banner.isHidden()
    assert banner.label_text() == summary_text(SUMMARY, catalog)

    (dismiss,) = banner.findChildren(QPushButton)
    dismiss.click()

    assert banner.isHidden()
    assert harness.summary.summary is None
