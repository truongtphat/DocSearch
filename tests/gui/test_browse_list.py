"""Browse in the list, the message line, the preview and the actions (M11-T13), offscreen.

The browse comes from the fake service (``browse-N.pdf`` files, invented). The preview service
and the opener are fakes: nothing reads an index or opens a document.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMainWindow
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import SearchOptions, SortOrder
from docsearch.gui.actions import ERROR_EXPORT_BROWSE, ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_contract import SearchRequest
from docsearch.gui.viewmodels.search_vm import Runner, SearchViewModel
from docsearch.gui.views.search_page import SearchPage
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import ResultListModel, RowKind
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.gui.widgets.row_paint import modified_day
from docsearch.search.query import SearchMode
from docsearch.services.export import ExportService
from docsearch.services.opening import OpenService
from docsearch.services.preview import PagePreview
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_actions import FakeClipboard, FakeCopies, FakeOpener, FakeSearch, FakeShell

pytestmark = pytest.mark.gui

PNG = b"\x89PNG\r\n\x1a\n"
FILE_TOTAL = 3


class FakePreviewService:
    """Answers preview requests for any file; records the unit numbers and the lookups."""

    def __init__(self) -> None:
        self.units: list[int] = []
        self.lookups: list[tuple[str, ...]] = []

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        self.units.append(unit_number)
        return PagePreview(image_png=PNG, text=None, highlights=(), match_count=0, unit_count=1)

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        self.lookups.append(tuple(words))
        return ()

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _browse_search(browse_total: int) -> tuple[SearchViewModel, FakeSearchService]:
    service = FakeSearchService(browse_total=browse_total)
    search = SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=sync_runner,
        today=lambda: date(2024, 10, 15),
    )
    search.set_types({FileKind.PDF})
    search.run()
    return search, service


def _list(qtbot: QtBot, search: SearchViewModel) -> tuple[ResultListView, ResultListModel]:
    model = ResultListModel(
        search.results, files=search.files, shows_groups=lambda: search.showing_groups
    )
    view = ResultListView(None, model.set_expanded)
    qtbot.addWidget(view)
    view.setModel(model)
    view.setItemDelegate(HitDelegate(model, english_catalog()))
    view.setUniformItemSizes(False)
    view.resize(480, 480)
    view.show()
    qtbot.waitExposed(view)
    return view, model


def _page(
    qtbot: QtBot, search: SearchViewModel, preview: PreviewViewModel | None = None
) -> SearchPage:
    host = QMainWindow()
    qtbot.addWidget(host)
    page = SearchPage(search, english_catalog(), host, preview=preview)
    host.setCentralWidget(page)
    host.resize(900, 700)
    host.show()
    qtbot.waitExposed(host)
    return page


def _message(page: SearchPage) -> str:
    return page._message.text()


def test_a_browse_row_paints_and_its_hit_has_no_snippet(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    view, model = _list(qtbot, search)

    view.grab()

    hit = model.hit_at(0)
    assert hit is not None
    assert hit.snippet == ""
    assert hit.unit_number == 1
    assert model.kind_at(0) is RowKind.HIT


def test_browse_rows_are_one_flat_row_per_file(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    _view, model = _list(qtbot, search)

    assert model.rowCount() == FILE_TOTAL
    assert search.showing_groups is False


def test_message_line_shows_the_count_and_the_newest_first_order(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    page = _page(qtbot, search)

    assert _message(page) == "3 files, newest first"


def test_message_line_says_no_file_matches_an_empty_browse(qtbot: QtBot) -> None:
    search, _service = _browse_search(0)
    page = _page(qtbot, search)

    assert _message(page) == "No files match these filters."


def test_message_line_says_oldest_first_after_the_oldest_sort(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    search.set_sort(SortOrder.OLDEST)
    search.run()
    page = _page(qtbot, search)

    assert _message(page) == "3 files, oldest first"


def test_a_blank_query_with_no_filter_shows_no_message(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    search.set_types(set())
    search.run()
    page = _page(qtbot, search)

    assert search.showing_browse is False
    assert _message(page) == ""


def test_selecting_a_browse_row_previews_unit_1_with_a_blank_query(qtbot: QtBot) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    previews = FakePreviewService()
    preview = PreviewViewModel(service=previews, runner=sync_runner)
    page = _page(qtbot, search, preview)

    page._list.setCurrentIndex(page._list_model.index(0))

    assert previews.units == [1]
    assert previews.lookups == []
    assert preview.error is None
    assert preview.current is not None


def test_open_of_a_browsed_file_opens_it_at_page_1(tmp_path: Path) -> None:
    search, _service = _browse_search(FILE_TOTAL)
    browsed = search.results.hit_at(0)
    assert browsed is not None
    real = tmp_path / "browse-1.pdf"
    real.write_bytes(b"%PDF-1.4 fictional")
    hit = replace(browsed, file_path=real)
    opener = FakeOpener()
    actions = _actions(tmp_path, opener=opener, search=search)

    actions.open_at_page(hit)

    assert opener.opened == [(real, 1)]
    assert actions.error is None


def test_export_of_a_browse_is_refused_and_writes_nothing(tmp_path: Path) -> None:
    runs: list[Callable[[], object]] = []

    def recording_runner[T](work: Callable[[], T], done: Callable[[T], None]) -> None:
        runs.append(work)
        done(work())

    request = SearchRequest(
        text="",
        mode=SearchMode.NORMAL,
        filters=None,
        browse=True,
        options=SearchOptions(),
    )
    actions = _actions(tmp_path, active=request, runner=recording_runner)
    target = tmp_path / "browse.xlsx"

    actions.export(target)

    assert actions.error == ERROR_EXPORT_BROWSE
    assert runs == []
    assert not target.exists()


def test_export_refusal_has_its_own_message() -> None:
    catalog: Catalog = english_catalog()
    assert catalog.t(ERROR_EXPORT_BROWSE) == "Type search words to export the results."


def _actions(
    tmp_path: Path,
    *,
    opener: FakeOpener | None = None,
    search: SearchViewModel | None = None,
    active: SearchRequest | None = None,
    runner: Runner = sync_runner,
) -> ActionsViewModel:
    shown = search.active_request if search is not None else active
    return ActionsViewModel(
        opening=OpenService(
            opener=opener or FakeOpener(), cache_path=lambda: tmp_path / "cache.json"
        ),
        shell=FakeShell(),
        copies=FakeCopies({}),
        export=ExportService(FakeSearch(())),
        clipboard=FakeClipboard(),
        runner=runner,
        search=_Active(shown),
    )


class _Active:
    """The search whose results are shown, as the actions see it."""

    def __init__(self, request: SearchRequest | None) -> None:
        self.active_request = request


def test_modified_day_is_the_local_day_of_the_file_or_none() -> None:
    noon = datetime(2024, 4, 5, 12, 0)
    dated = replace(_browsed_hit(), file_mtime_ns=int(noon.timestamp()) * 1_000_000_000)

    assert modified_day(dated) == "2024-04-05"
    assert modified_day(replace(dated, file_mtime_ns=0)) is None


def _browsed_hit() -> SearchHit:
    return SearchHit(
        file_path=Path("Contracts") / "browse-9.pdf",
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=1,
        snippet="",
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=0.0,
    )
