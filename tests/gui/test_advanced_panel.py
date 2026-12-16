"""The Advanced panel of the search tab (M11-T14): folded by default, the toggle with its count,
the "Filtered: ..." line, every control calling its view-model setter once, the disabled controls
with their tooltips, Reset all, keyboard reach, the 1280 px fit and the remembered open state.

The panel only draws the view model: the tests use a fake service that records every search and
fictional sample words. The view model's "today" is fixed, so the period dates are known.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import QAbstractItemModel, QDate, Qt
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.gui.container import advanced_panel_saver
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.advanced_rows import MATCH_ORDER, PERIOD_ORDER, SORT_ORDER
from docsearch.gui.views.main_window import MainWindow
from docsearch.search.query import MatchType, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_dialog_look import themed  # noqa: F401 - pytest fixture: the real theme

pytestmark = pytest.mark.gui

SCREEN_WIDTH_PX = 1280  # the smallest screen the staff laptops use (1366x768, less the frame)
TODAY = date(2024, 6, 15)
TIP_CONTAINS = "'Contains' ignores accents."
TIP_TYPOS = "OCR typos work only with 'All words'."
TOGGLE_CLOSED = "Advanced ▾"
TOGGLE_OPEN = "Advanced ▴"


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _model(service: FakeSearchService, catalog: Catalog) -> SearchViewModel:
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
        today=lambda: TODAY,
    )


def _window(
    qtbot: QtBot,
    service: FakeSearchService,
    catalog: Catalog,
    *,
    advanced_open: bool = False,
    remember: Callable[[bool], None] | None = None,
) -> tuple[MainWindow, SearchViewModel]:
    search = _model(service, catalog)
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(
        search,
        shell,
        catalog,
        advanced_open=advanced_open,
        remember_advanced_open=remember,
    )
    qtbot.addWidget(window)
    window.show()
    return window, search


def _typed(qtbot: QtBot, service: FakeSearchService) -> tuple[MainWindow, SearchViewModel]:
    """A shown window with a query typed (typing starts no search)."""
    window, search = _window(qtbot, service, english_catalog())
    window.search_page._edit.setText("hop dong")
    assert service.calls == []
    return window, search


def _searches(service: FakeSearchService) -> int:
    return len(service.calls) + len(service.file_calls)


def _focusable(widget: QWidget) -> bool:
    return bool(widget.focusPolicy() & Qt.FocusPolicy.TabFocus)


def _enabled_flags(model: QAbstractItemModel, count: int) -> list[bool]:
    """Whether each row (item) of a combo box's model is enabled."""
    return [
        bool(model.flags(model.index(row, 0)) & Qt.ItemFlag.ItemIsEnabled) for row in range(count)
    ]


# --- folding and the toggle -----------------------------------------------------------------
def test_the_panel_is_folded_by_default(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())

    assert window.search_page.filters.panel.isVisible() is False


def test_checking_the_toggle_opens_the_panel(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())

    window.search_page.filters._toggle.setChecked(True)

    assert window.search_page.filters.panel.isVisible() is True


def test_advanced_open_starts_the_panel_open(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog(), advanced_open=True)

    assert window.search_page.filters.panel.isVisible() is True
    assert window.search_page.filters._toggle.isChecked() is True


def test_a_user_toggle_remembers_the_open_state(qtbot: QtBot) -> None:
    remembered: list[bool] = []
    window, _search = _window(
        qtbot, FakeSearchService(), english_catalog(), remember=remembered.append
    )

    window.search_page.filters._toggle.click()
    window.search_page.filters._toggle.click()

    assert remembered == [True, False]


def test_the_toggle_text_is_closed_by_default(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())

    assert window.search_page.filters._toggle.text() == TOGGLE_CLOSED


def test_the_toggle_text_shows_the_count_of_options_in_use(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters
    filters._toggle.setChecked(True)

    filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.ANY))
    filters._sort.setCurrentIndex(SORT_ORDER.index(SortOrder.NEWEST))

    assert filters._toggle.text() == f"{TOGGLE_OPEN} (2)"


# --- the "Filtered: ..." line ---------------------------------------------------------------
def test_the_filtered_line_is_hidden_on_defaults(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())

    assert window.search_page._filtered.isHidden() is True


def test_the_filtered_line_names_the_options_in_use_and_hides_after_reset_all(
    qtbot: QtBot,
) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters
    filters._toggle.setChecked(True)
    filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.ANY))
    filters._sort.setCurrentIndex(SORT_ORDER.index(SortOrder.NEWEST))

    assert window.search_page._filtered.text() == "Filtered: Any word · Newest first"
    assert window.search_page._filtered.isHidden() is False

    filters._reset.click()

    assert window.search_page._filtered.isHidden() is True


# --- each control calls its setter and runs once --------------------------------------------
def test_the_match_box_sets_the_match_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    # the default is the exact phrase (D-093), so the box changes to All words here
    window.search_page.filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.ALL))

    assert search.match is MatchType.ALL
    assert _searches(service) == 1
    assert service.calls[-1].match is MatchType.ALL


def test_the_accents_box_sets_exact_mode_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    window.search_page.filters._accents.setChecked(True)

    assert search.mode is SearchMode.EXACT
    assert _searches(service) == 1
    assert service.calls[-1].mode is SearchMode.EXACT


def test_the_fuzzy_box_sets_fuzzy_mode_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    window.search_page.filters._fuzzy.setChecked(True)

    assert search.fuzzy is True
    assert _searches(service) == 1
    assert service.calls[-1].mode is SearchMode.FUZZY


def test_the_sort_box_sets_the_sort_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    window.search_page.filters._sort.setCurrentIndex(SORT_ORDER.index(SortOrder.NEWEST))

    assert search.sort is SortOrder.NEWEST
    assert _searches(service) == 1
    assert service.calls[-1].sort is SortOrder.NEWEST


def test_the_period_box_sets_the_period_and_the_dates_follow(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    window.search_page.filters._period.setCurrentIndex(PERIOD_ORDER.index(Period.LAST_MONTH) + 1)

    assert search.period is Period.LAST_MONTH
    assert search.date_from == date(2024, 5, 1)
    assert search.date_to == date(2024, 5, 31)
    assert window.search_page.filters._from.date() == QDate(2024, 5, 1)
    assert window.search_page.filters._to.date() == QDate(2024, 5, 31)
    assert _searches(service) == 1
    assert service.calls[-1].period is Period.LAST_MONTH


def test_a_date_box_clears_the_period_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)
    filters = window.search_page.filters
    filters._period.setCurrentIndex(PERIOD_ORDER.index(Period.LAST_MONTH) + 1)

    filters._from.setDate(QDate(2024, 5, 10))

    assert search.period is None
    assert filters._period.currentIndex() == 0
    assert search.date_from == date(2024, 5, 10)
    assert _searches(service) == 2


def test_the_group_box_sets_the_grouping_and_runs_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)

    window.search_page.filters._group.setChecked(True)

    assert search.grouped is True
    assert _searches(service) == 1


# --- disabled controls ----------------------------------------------------------------------
def test_contains_disables_accents_with_its_tip(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters

    filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.CONTAINS))

    assert filters._accents.isEnabled() is False
    assert filters._accents.toolTip() == TIP_CONTAINS


def test_any_word_keeps_the_typos_option_enabled(qtbot: QtBot) -> None:
    """D-093: choosing OCR typos switches the match to All words, so any word does not block it."""
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters

    filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.ANY))

    assert filters._fuzzy.isEnabled() is True


def test_fuzzy_on_disables_the_four_other_match_items(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters

    filters._fuzzy.setChecked(True)

    model = filters._match.model()
    assert _enabled_flags(model, len(MATCH_ORDER)) == [True, False, False, False, False]
    assert filters._match.itemData(1, Qt.ItemDataRole.ToolTipRole) == TIP_TYPOS


def test_back_to_defaults_enables_every_control_again(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters
    filters._fuzzy.setChecked(True)

    filters._fuzzy.setChecked(False)

    assert _enabled_flags(filters._match.model(), len(MATCH_ORDER)) == [True] * len(MATCH_ORDER)
    assert filters._accents.isEnabled() is True
    assert filters._fuzzy.isEnabled() is True
    assert filters._accents.toolTip() == ""


# --- Reset all -------------------------------------------------------------------------------
def test_reset_all_restores_the_defaults_and_searches_once(qtbot: QtBot) -> None:
    service = FakeSearchService()
    window, search = _typed(qtbot, service)
    filters = window.search_page.filters
    filters._toggle.setChecked(True)
    filters._match.setCurrentIndex(MATCH_ORDER.index(MatchType.ANY))
    filters._sort.setCurrentIndex(SORT_ORDER.index(SortOrder.NEWEST))
    before = _searches(service)

    filters._reset.click()

    assert search.options_count == 0
    assert search.match is MatchType.PHRASE
    assert search.sort is SortOrder.RELEVANCE
    assert filters._match.currentIndex() == MATCH_ORDER.index(MatchType.PHRASE)  # D-093
    assert filters._sort.currentIndex() == 0
    assert _searches(service) == before + 1
    assert search.query == "hop dong"


# --- keyboard --------------------------------------------------------------------------------
def test_the_toggle_and_every_panel_control_take_tab_focus(qtbot: QtBot) -> None:
    window, _search = _window(qtbot, FakeSearchService(), english_catalog())
    filters = window.search_page.filters
    controls = [
        filters._toggle,
        filters._match,
        filters._accents,
        filters._fuzzy,
        filters._sort,
        filters._group,
        filters._period,
        filters._from,
        filters._to,
        filters._pdf,
        filters._word,
        filters.panel.folder_button,
        filters.panel.folder_clear,
        filters._reset,
    ]

    assert all(_focusable(control) for control in controls)


def test_space_on_the_focused_toggle_opens_the_panel(qtbot: QtBot) -> None:
    remembered: list[bool] = []
    window, _search = _window(
        qtbot, FakeSearchService(), english_catalog(), remember=remembered.append
    )
    toggle = window.search_page.filters._toggle
    toggle.setFocus()

    qtbot.keyClick(toggle, Qt.Key.Key_Space)

    assert window.search_page.filters.panel.isVisible() is True
    assert remembered == [True]


# --- layout ----------------------------------------------------------------------------------
@pytest.mark.usefixtures("themed")
@pytest.mark.parametrize("language", ["vi", "en"])
@pytest.mark.parametrize("advanced_open", [False, True])
def test_the_search_filters_fit_a_1280_px_screen(
    qtbot: QtBot, language: str, advanced_open: bool
) -> None:
    catalog = english_catalog()
    catalog.set_language(language)
    window, _search = _window(qtbot, FakeSearchService(), catalog, advanced_open=advanced_open)

    assert window.search_page.filters.minimumSizeHint().width() <= SCREEN_WIDTH_PX
    assert window.minimumSizeHint().width() <= SCREEN_WIDTH_PX


# --- remembered open state -------------------------------------------------------------------
def test_the_open_state_round_trips_through_the_config_file(tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"

    write_settings(Settings(advanced_open=True), config_file)

    assert load_settings(config_file).advanced_open is True


def test_the_saver_stores_only_the_open_state(tmp_path: Path) -> None:
    config_file = tmp_path / "config.toml"
    write_settings(Settings(group_by_file=False), config_file)

    advanced_panel_saver(config_file)(True)

    stored = load_settings(config_file)
    assert stored.advanced_open is True
    assert stored.group_by_file is False
