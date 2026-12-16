"""Saved searches in the window (M5-T06): the panel lists them, a rerun fills the search controls.

The view models are real; the service and the search are the fakes of the other saved-search
tests. Nothing here opens an index or a document.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.search_spec import FilterSpec, MatchType, SearchMode, SearchOptions
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess, ProcessHandle
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.widgets.saved_searches_panel import SavedSearchesPanel
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_saved_searches_vm import FakeSavedService

pytestmark = pytest.mark.gui

FILTERS = FilterSpec(folder="Contracts", kinds=("pdf",), modified_from=date(2024, 3, 1))


def _no_launch(args: Sequence[str]) -> ProcessHandle:
    raise AssertionError(f"the window must not start the indexer: {list(args)!r}")


def _parts(
    qtbot: QtBot, catalog: Catalog | None = None
) -> tuple[
    MainWindow, FakeSearchService, SearchViewModel, SavedSearchesViewModel, FakeSavedService
]:
    text = english_catalog() if catalog is None else catalog
    search_service = FakeSearchService()
    saved_service = FakeSavedService()
    search = SearchViewModel(
        service=search_service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
        recent=saved_service,
    )
    saved = SavedSearchesViewModel(
        service=saved_service,
        search=search,
        index_exists=lambda: True,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, text, saved=saved)
    qtbot.addWidget(window)
    window.show()
    return window, search_service, search, saved, saved_service


def test_rerun_fills_the_search_box_mode_and_dates_and_runs_once(qtbot: QtBot) -> None:
    window, search_service, search, saved, saved_service = _parts(qtbot)
    search_id = saved_service.save("Hop dong", "tong tien", SearchMode.FUZZY, FILTERS)
    # OCR typos are stored with All words, as the app saves them (D-093); the fake keeps no options
    row = saved_service.rows[search_id]
    saved_service.rows[search_id] = replace(row, options=SearchOptions(match=MatchType.ALL))
    saved.refresh()
    calls_before = len(search_service.calls)

    saved.rerun(search_id)

    assert window.search_page._edit.text() == "tong tien"
    assert window.search_page.filters._fuzzy.isChecked()
    assert window.search_page.filters._from.date().toString("yyyy-MM-dd") == "2024-03-01"
    assert window.search_page.filters._to.date() == window.search_page.filters._to.minimumDate()
    assert len(search_service.calls) == calls_before + 1
    assert search.active_request is not None
    assert search.active_request.filters == FILTERS


def test_typing_after_a_rerun_still_searches_with_the_new_text(qtbot: QtBot) -> None:
    window, search_service, _search, saved, saved_service = _parts(qtbot)
    search_id = saved_service.save("Hop dong", "tong tien", SearchMode.NORMAL, None)
    saved.refresh()
    saved.rerun(search_id)

    window.search_page._run_now()

    assert search_service.calls[-1].text == "tong tien"


def test_panel_lists_saved_and_recent_searches_by_their_labels(qtbot: QtBot) -> None:
    text = english_catalog()
    saved_service = FakeSavedService()
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
    )
    saved = SavedSearchesViewModel(
        service=saved_service,
        search=search,
        index_exists=lambda: True,
        runner=sync_runner,
    )
    saved_service.save("Named one", "named query", SearchMode.NORMAL, None)
    saved_service.record_recent("recent query", SearchMode.NORMAL, None)

    panel = SavedSearchesPanel(saved, text)
    qtbot.addWidget(panel)
    saved.refresh()

    assert [panel._saved_list.item(row).text() for row in range(panel._saved_list.count())] == [
        "Named one"
    ]
    assert [panel._recent_list.item(row).text() for row in range(panel._recent_list.count())] == [
        "recent query"
    ]
