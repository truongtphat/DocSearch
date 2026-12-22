"""Overview page (M8-T06): tiles show the view model's numbers, clicks, the empty state, the
language switch, the hidden-tab rule, and the tab order of the main window.

The page runs offscreen. Numbers are read back through the tiles' ``value()`` and the donut's
``total()``, so the test sees what the user sees.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable, Sequence
from typing import NoReturn

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.views.main_window import (
    TAB_OVERVIEW,
    TAB_SEARCH,
    TAB_SETTINGS,
    MainWindow,
)
from docsearch.gui.views.overview_page import OverviewPage
from docsearch.gui.widgets.stat_tile import StatTile
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log

pytestmark = pytest.mark.gui


class FakeShell:
    """Holds the last report and publishes new ones to its subscribers."""

    def __init__(self, report: StatusReport) -> None:
        self._state = ShellState(status=report, daemon=DaemonState.STOPPED)
        self._subscribers: list[Callable[[ShellState], None]] = []

    @property
    def state(self) -> ShellState:
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        self._subscribers.append(callback)
        return lambda: self._subscribers.remove(callback)

    def publish(self, report: StatusReport) -> None:
        self._state = ShellState(status=report, daemon=DaemonState.STOPPED)
        for callback in tuple(self._subscribers):
            callback(self._state)


def _report() -> StatusReport:
    return StatusReport(
        indexed=True,
        files_by_state={
            FileState.COMPLETE: 5,
            FileState.TEXT_DONE: 1,
            FileState.OCR_PENDING: 2,
            FileState.FAILED: 3,
        },
        ocr=OcrProgress(done=4, total=10, failed=1, paused=True),
        failures_by_reason={FailureReason.ENCRYPTED: 2, FailureReason.TIMEOUT: 1},
        files_by_kind={FileKind.PDF: 6, FileKind.DOCX: 2, FileKind.XLSX: 1},
        pages=321,
    )


def _page(
    qtbot: QtBot,
    shell: FakeShell,
    catalog: Catalog,
    *,
    on_problems: Callable[[], None] = lambda: None,
    on_settings: Callable[[], None] = lambda: None,
) -> tuple[OverviewPage, OverviewViewModel]:
    vm = OverviewViewModel(shell)
    page = OverviewPage(vm, catalog, on_problems=on_problems, on_settings=on_settings)
    qtbot.addWidget(page)
    return page, vm


def _tiles(page: OverviewPage) -> dict[str, StatTile]:
    return {tile.label(): tile for tile in page.findChildren(StatTile)}


def test_tiles_show_the_view_model_numbers(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _vm = _page(qtbot, FakeShell(_report()), catalog)
    page.show()
    tiles = _tiles(page)
    assert tiles["Files"].value() == 9
    assert tiles["Pages"].value() == 321
    assert tiles["Pages waiting for OCR"].value() == 5
    assert tiles["Problems to check"].value() == 3


def test_problems_tile_click_calls_on_problems(qtbot: QtBot) -> None:
    calls: list[None] = []
    page, _vm = _page(
        qtbot, FakeShell(_report()), english_catalog(), on_problems=lambda: calls.append(None)
    )
    page.show()
    qtbot.waitExposed(page)
    tile = _tiles(page)["Problems to check"]
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton)
    assert calls == [None]


def test_four_tiles_and_no_chart(qtbot: QtBot) -> None:
    page, _vm = _page(qtbot, FakeShell(_report()), english_catalog())
    page.show()
    assert len(page.findChildren(StatTile)) == 4
    assert importlib.util.find_spec("docsearch.gui.widgets.donut_chart") is None
    assert importlib.util.find_spec("docsearch.gui.widgets.bar_chart") is None


def test_state_line_shows_the_counts_of_the_states(qtbot: QtBot) -> None:
    # The state counts are text now (M14-T14). The failed files are left out: the problems tile
    # counts them instead.
    catalog = english_catalog()
    page, _vm = _page(qtbot, FakeShell(_report()), catalog)
    page.show()
    done = f"{catalog.t('bucket.complete')}:"
    (line,) = [label.text() for label in page.findChildren(QLabel) if done in label.text()]
    assert f"{catalog.t('bucket.complete')}: 5" in line
    assert f"{catalog.t('bucket.ocr_pending')}: 2" in line
    assert catalog.t("bucket.failed") not in line


def test_empty_index_shows_settings_button_and_calls_handler(qtbot: QtBot) -> None:
    calls: list[None] = []
    shell = FakeShell(StatusReport(indexed=False))
    page, _vm = _page(qtbot, shell, english_catalog(), on_settings=lambda: calls.append(None))
    page.show()
    tile = _tiles(page)["Files"]
    assert not tile.isVisibleTo(page)
    # The Extract archives button lives in the same page but is hidden in the empty state (M9-T10).
    buttons = [button for button in page.findChildren(QPushButton) if button.isVisibleTo(page)]
    assert [button.text() for button in buttons] == ["Open Settings"]
    buttons[0].click()
    assert calls == [None]


def test_indexed_index_shows_the_rows(qtbot: QtBot) -> None:
    page, _vm = _page(qtbot, FakeShell(_report()), english_catalog())
    page.show()
    assert _tiles(page)["Files"].isVisibleTo(page)


def test_language_switch_changes_the_tile_labels(qtbot: QtBot) -> None:
    catalog = english_catalog()
    page, _vm = _page(qtbot, FakeShell(_report()), catalog)
    page.show()
    catalog.set_language("vi")
    labels = {tile.label() for tile in page.findChildren(StatTile)}
    assert "Tài liệu" in labels
    assert "Files" not in labels


def test_hidden_page_does_not_follow_the_shell(qtbot: QtBot) -> None:
    shell = FakeShell(_report())
    page, vm = _page(qtbot, shell, english_catalog())
    page.show()
    page.hide()
    shell.publish(StatusReport(indexed=True, pages=999))
    assert vm.overview.pages == 321
    page.show()
    assert vm.overview.pages == 999
    assert _tiles(page)["Pages"].value() == 999


def test_overview_follows_search_and_search_stays_the_start_tab(qtbot: QtBot) -> None:
    # M14-T05: the top bar orders the tabs (search, invoices, overview, ...); Overview is no
    # longer first, and the window still starts on Search.
    window = _window(qtbot, english_catalog(), FakeShell(_report()))
    assert window.top_bar.tab_ids() == (TAB_SEARCH, TAB_OVERVIEW)
    assert window.current_tab() == TAB_SEARCH


def test_settings_button_of_the_overview_opens_the_settings_tab(qtbot: QtBot) -> None:
    # M14-T05 locator edit: set_settings_handler is gone; the button opens the Settings tab.
    catalog = english_catalog()
    window = _window(
        qtbot,
        catalog,
        FakeShell(StatusReport(indexed=False)),
        settings_factory=_settings_factory(catalog),
    )
    window.show_tab(TAB_OVERVIEW)
    (button,) = [
        child for child in window.findChildren(QPushButton) if child.text() == "Open Settings"
    ]
    button.click()
    assert window.current_tab() == TAB_SETTINGS


def _settings_factory(catalog: Catalog) -> Callable[[], SettingsViewModel]:
    """A settings view model over fakes, built again on every call, as the app does."""
    log = Log()
    return lambda: SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )


def _window(
    qtbot: QtBot,
    catalog: Catalog,
    shell: FakeShell,
    settings_factory: Callable[[], SettingsViewModel] | None = None,
) -> MainWindow:
    """The main window with the Overview, over the fakes of the search tests."""
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    window_shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(
        search,
        window_shell,
        catalog,
        overview=OverviewViewModel(shell),
        settings_factory=settings_factory,
    )
    qtbot.addWidget(window)
    return window


def _no_launch(args: Sequence[str]) -> NoReturn:
    raise AssertionError(f"the overview must not start the indexer: {args!r}")
