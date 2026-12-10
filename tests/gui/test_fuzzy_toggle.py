"""The "Allow small spelling differences" checkbox (M6-T05): it sets the fuzzy mode, re-runs the
query, mirrors the view model and shows its tooltip in both languages.

The fake search service records every call, so the tests see the mode each search was run with.
Nothing here reads an index or a document; the sample words are fictional.
"""

from __future__ import annotations

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.search_spec import SearchOptions
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.filter_bar import MODES
from docsearch.gui.views.main_window import MainWindow
from docsearch.search.query import FilterSpec, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

_NO_OPTIONS = SearchOptions()


pytestmark = pytest.mark.gui

TIP_EN_PART = "small typing or spelling difference"
TIP_VI_START = "Cũng tìm các từ"
LABEL_EN = "Allow small spelling differences"
LABEL_VI = "Cho phép sai khác nhỏ về chính tả"


class FakeRecorder:
    """Keeps the recent searches the view model hands over."""

    def __init__(self) -> None:
        self.recorded: list[tuple[str, SearchMode]] = []

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        """Remember the search; the filters are not needed here."""
        del filters
        self.recorded.append((query, mode))


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _model(
    service: FakeSearchService, catalog: Catalog, recent: FakeRecorder | None = None
) -> SearchViewModel:
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        recent=recent,
    )


def _window(
    qtbot: QtBot, service: FakeSearchService, catalog: Catalog
) -> tuple[MainWindow, SearchViewModel]:
    search = _model(service, catalog)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog)
    qtbot.addWidget(window)
    window.show()
    return window, search


def test_a_new_session_starts_without_fuzzy_matching() -> None:
    model = _model(FakeSearchService(), english_catalog())

    assert model.fuzzy is False
    assert model.mode is SearchMode.NORMAL


def test_set_fuzzy_switches_the_mode_both_ways() -> None:
    model = _model(FakeSearchService(), english_catalog())

    model.set_fuzzy(True)
    assert model.mode is SearchMode.FUZZY
    assert model.fuzzy is True

    model.set_fuzzy(False)
    assert model.mode is SearchMode.NORMAL
    assert model.fuzzy is False


def test_turning_fuzzy_off_keeps_exact_mode() -> None:
    model = _model(FakeSearchService(), english_catalog())
    model.set_mode(SearchMode.EXACT)

    model.set_fuzzy(False)

    assert model.mode is SearchMode.EXACT
    assert model.fuzzy is False


def test_checkbox_toggle_reruns_the_query_with_fuzzy_mode(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, _search = _window(qtbot, service, english_catalog())
    window.search_page._edit.setText("hop dong")
    assert service.calls == []

    window.search_page.filters._fuzzy.setChecked(True)

    assert service.calls[-1].mode is SearchMode.FUZZY
    assert service.calls[-1].text == "hop dong"
    window.search_page.filters._fuzzy.setChecked(False)
    assert service.calls[-1].mode is SearchMode.NORMAL
    assert len(service.calls) == 2


def test_checkbox_mirrors_the_view_model_without_starting_a_search(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _window(qtbot, service, english_catalog())
    window.search_page._edit.setText("hop dong")

    search.set_fuzzy(True)

    assert window.search_page.filters._fuzzy.isChecked() is True
    assert service.calls == []  # showing the state starts no search

    window.search_page.filters._mode.setCurrentIndex(MODES.index(SearchMode.EXACT))

    assert window.search_page.filters._fuzzy.isChecked() is False


def test_checkbox_is_unchecked_in_a_new_window(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())

    assert window.search_page.filters._fuzzy.isChecked() is False


def test_fuzzy_search_is_remembered_with_its_mode() -> None:
    recorder = FakeRecorder()
    search = _model(FakeSearchService(), english_catalog(), recorder)
    search.set_query("hop dong")

    search.set_fuzzy(True)
    search.run()

    assert recorder.recorded == [("hop dong", SearchMode.FUZZY)]


def test_tooltip_and_label_are_shown_in_both_languages(qtbot: QtBot) -> None:
    catalog = english_catalog()
    window, _search = _window(qtbot, FakeSearchService(), catalog)

    assert window.search_page.filters._fuzzy.text() == LABEL_EN
    assert TIP_EN_PART in window.search_page.filters._fuzzy.toolTip()
    assert "near matches" in window.search_page.filters._fuzzy.toolTip()

    catalog.set_language("vi")

    assert window.search_page.filters._fuzzy.text() == LABEL_VI
    assert window.search_page.filters._fuzzy.toolTip().startswith(TIP_VI_START)


def test_shipped_catalogs_have_the_label_and_tooltip_in_vietnamese_and_english() -> None:
    en = english_catalog()
    vi = load_catalog()
    vi.set_language("vi")

    assert en.t("fuzzy.label") == LABEL_EN
    assert vi.t("fuzzy.label") == LABEL_VI
    assert en.t("fuzzy.tip").startswith("Also finds words")
    assert vi.t("fuzzy.tip").startswith(TIP_VI_START)
