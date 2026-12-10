"""Result actions (M5-T05): each action calls the right collaborator, failures become error keys.

Every collaborator is a fake: the opener, the shell (print and Explorer), the clipboard and the
copy service. Paths are fictional and point at files this test writes into ``tmp_path``. The
export test writes a real workbook there, and nothing opens a real document.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListView, QMainWindow, QToolBar
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.gui.actions import (
    ERROR_ACTION,
    ERROR_COPY,
    ERROR_EXPORT_EMPTY,
    ERROR_EXPORT_EXISTS,
    ERROR_MOVED,
    ERROR_PRINT,
    NOTICE_COPIED_PATH,
    NOTICE_COPIED_TEXT,
    NOTICE_COPY_MADE,
    NOTICE_EXPORTED,
    ActionsViewModel,
    Notice,
    ResultActions,
)
from docsearch.gui.i18n import load_catalog
from docsearch.gui.viewmodels.result_model import ResultModel
from docsearch.gui.viewmodels.search_vm import SearchRequest
from docsearch.gui.views.result_actions_view import ResultActionsView
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.ocr.searchable_copy import CopyError
from docsearch.platform.opener import PrintUnavailableError
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.export import ExportService
from docsearch.services.opening import OpenService
from docsearch.services.search import SearchResult

pytestmark = pytest.mark.gui

SNIPPET = "Tổng giá trị hợp đồng 500 triệu"
COPY_NAME = "copy-of-contract.pdf"


class FakeOpener:
    """Records what the viewer call asked for; ``error`` is raised instead when set."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.opened: list[tuple[Path, int]] = []
        self.shown: list[Path] = []

    def open_at_page(self, path: Path, page: int) -> str:
        if self.error is not None:
            raise self.error
        self.opened.append((path, page))
        return "fake"

    def show_in_folder(self, path: Path) -> None:
        self.shown.append(path)


class FakeShell:
    """Records print and Explorer requests; nothing is printed or shown. ``error`` is raised."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.printed: list[Path] = []
        self.revealed: list[Path] = []

    def print_file(self, path: Path) -> None:
        if self.error is not None:
            raise self.error
        self.printed.append(path)

    def reveal(self, path: Path) -> None:
        self.revealed.append(path)


class FakeClipboard:
    """Keeps the last text put on the clipboard."""

    def __init__(self) -> None:
        self.text: str | None = None

    def set_text(self, text: str) -> None:
        self.text = text


class FakeCopies:
    """Knows the index ids of some paths and makes copies on request."""

    def __init__(self, ids: dict[Path, int], *, error: DocSearchError | None = None) -> None:
        self._ids = ids
        self._error = error
        self.ensured: list[int] = []
        self.copy_path = Path("app-data") / "copies" / COPY_NAME

    def file_id_for(self, path: Path) -> int | None:
        return self._ids.get(path)

    def ensure_copy(self, file_id: int) -> Path:
        if self._error is not None:
            raise self._error
        self.ensured.append(file_id)
        return self.copy_path


class FakeSearch:
    """Serves one page of hits for any query and records the request it was given."""

    def __init__(self, hits: tuple[SearchHit, ...]) -> None:
        self._hits = hits
        self.calls: list[tuple[str, SearchMode, FilterSpec | None]] = []

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = 100,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        self.calls.append((text, mode, filters))
        return SearchResult(
            hits=self._hits, total=len(self._hits), page=page, page_size=page_size, elapsed=0.0
        )


class FakeActiveSearch:
    """The search whose results are shown; ``None`` when nothing is shown."""

    def __init__(self, request: SearchRequest | None) -> None:
        self.active_request = request


def _run_now(work: Callable[[], Any], done: Callable[[Any], None]) -> None:
    done(work())


class Rig:
    """An :class:`ActionsViewModel` with fakes, and the fakes themselves."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        copies: FakeCopies,
        active: SearchRequest | None,
        shell: FakeShell | None = None,
        opener: FakeOpener | None = None,
    ) -> None:
        self.opener = FakeOpener() if opener is None else opener
        self.shell = FakeShell() if shell is None else shell
        self.clipboard = FakeClipboard()
        self.copies = copies
        self.search = FakeSearch((_hit(tmp_path / "Hop dong.pdf", 1),))
        self.model = ActionsViewModel(
            opening=OpenService(opener=self.opener, cache_path=lambda: tmp_path / "cache.json"),
            shell=self.shell,
            copies=copies,
            export=ExportService(self.search),
            clipboard=self.clipboard,
            runner=_run_now,
            search=FakeActiveSearch(active),
        )


def _hit(path: Path, page: int, snippet: str = SNIPPET) -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=page,
        snippet=snippet,
        highlights=((0, 5),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def _pdf(tmp_path: Path, name: str = "Hop dong.pdf") -> Path:
    path = tmp_path / name
    path.write_bytes(b"%PDF-1.4 fictional")
    return path


def _request() -> SearchRequest:
    return SearchRequest(text="tong gia tri", mode=SearchMode.NORMAL, filters=None)


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    return _pdf(tmp_path)


@pytest.fixture
def rig(tmp_path: Path, pdf: Path) -> Rig:
    return Rig(tmp_path, copies=FakeCopies({pdf: 7}), active=_request())


def test_open_at_page_asks_the_opener_for_the_hits_page(rig: Rig, pdf: Path) -> None:
    rig.model.open_at_page(_hit(pdf, 4))

    assert rig.opener.opened == [(pdf, 4)]
    assert rig.model.error is None


def test_show_in_folder_selects_the_hits_file(rig: Rig, pdf: Path) -> None:
    rig.model.show_in_folder(_hit(pdf, 4))

    assert rig.opener.shown == [pdf]
    assert rig.opener.opened == []


def test_copy_path_puts_the_full_path_on_the_clipboard(rig: Rig, pdf: Path) -> None:
    rig.model.copy_path(_hit(pdf, 1))

    assert rig.clipboard.text == str(pdf)
    assert rig.model.notice == Notice(NOTICE_COPIED_PATH)


def test_copy_text_copies_the_snippet_not_the_whole_page(rig: Rig, pdf: Path) -> None:
    rig.model.copy_text(_hit(pdf, 1, snippet="Doan trich ngan"))

    assert rig.clipboard.text == "Doan trich ngan"
    assert rig.model.notice == Notice(NOTICE_COPIED_TEXT)


def test_print_file_uses_the_shell_print_call(rig: Rig, pdf: Path) -> None:
    rig.model.print_file(_hit(pdf, 1))

    assert rig.shell.printed == [pdf]
    assert rig.model.error is None


def test_print_without_a_print_shell_sets_the_print_error(tmp_path: Path, pdf: Path) -> None:
    shell = FakeShell(PrintUnavailableError("printing is not available here"))
    rig = Rig(tmp_path, copies=FakeCopies({pdf: 7}), active=_request(), shell=shell)

    rig.model.print_file(_hit(pdf, 1))

    assert rig.model.error == ERROR_PRINT


def test_searchable_copy_makes_the_copy_and_shows_it(rig: Rig, pdf: Path) -> None:
    rig.model.make_searchable_copy(_hit(pdf, 1))

    assert rig.copies.ensured == [7]
    assert rig.shell.revealed == [rig.copies.copy_path]
    assert rig.model.notice == Notice(NOTICE_COPY_MADE)


def test_searchable_copy_of_a_file_not_in_the_index_sets_the_copy_error(
    tmp_path: Path, pdf: Path
) -> None:
    rig = Rig(tmp_path, copies=FakeCopies({}), active=_request())

    rig.model.make_searchable_copy(_hit(pdf, 1))

    assert rig.model.error == ERROR_COPY
    assert rig.copies.ensured == []
    assert rig.shell.revealed == []


def test_failed_copy_sets_the_copy_error_and_reveals_nothing(tmp_path: Path, pdf: Path) -> None:
    rig = Rig(
        tmp_path, copies=FakeCopies({pdf: 7}, error=CopyError("OCR did not finish")), active=None
    )

    rig.model.make_searchable_copy(_hit(pdf, 1))

    assert rig.model.error == ERROR_COPY
    assert rig.shell.revealed == []


def test_export_writes_the_shown_results_and_reports_the_rows(rig: Rig, tmp_path: Path) -> None:
    target = tmp_path / "docsearch-results.xlsx"

    rig.model.export(target)

    assert rig.search.calls == [("tong gia tri", SearchMode.NORMAL, None)]
    assert rig.model.notice == Notice(NOTICE_EXPORTED, 1)
    workbook = load_workbook(target, read_only=True)
    try:
        sheet = workbook.active
        assert sheet is not None
        assert [row[0] for row in sheet.iter_rows(values_only=True)] == ["File", "Hop dong.pdf"]
    finally:
        workbook.close()


def test_export_refuses_an_existing_file_unless_overwrite_is_asked(
    rig: Rig, tmp_path: Path
) -> None:
    target = tmp_path / "docsearch-results.xlsx"
    target.write_bytes(b"keep me")

    rig.model.export(target)

    assert rig.model.error == ERROR_EXPORT_EXISTS
    assert target.read_bytes() == b"keep me"


def test_export_with_overwrite_replaces_the_file(rig: Rig, tmp_path: Path) -> None:
    target = tmp_path / "docsearch-results.xlsx"
    target.write_bytes(b"old")

    rig.model.export(target, overwrite=True)

    assert rig.model.notice == Notice(NOTICE_EXPORTED, 1)
    assert target.read_bytes() != b"old"


def test_export_without_shown_results_sets_the_empty_error(tmp_path: Path, pdf: Path) -> None:
    rig = Rig(tmp_path, copies=FakeCopies({pdf: 7}), active=None)

    rig.model.export(tmp_path / "out.xlsx")

    assert rig.model.error == ERROR_EXPORT_EMPTY
    assert not (tmp_path / "out.xlsx").exists()


@pytest.mark.parametrize(
    "action",
    ["open_at_page", "show_in_folder", "print_file", "make_searchable_copy"],
)
def test_moved_file_sets_the_moved_error_and_calls_nothing(
    rig: Rig, tmp_path: Path, action: str
) -> None:
    gone = _hit(tmp_path / "Da chuyen.pdf", 2)

    getattr(rig.model, action)(gone)

    assert rig.model.error == ERROR_MOVED
    assert rig.opener.opened == []
    assert rig.opener.shown == []
    assert rig.shell.printed == []
    assert rig.shell.revealed == []


def test_a_quick_action_that_fails_for_another_reason_sets_the_action_error(
    tmp_path: Path, pdf: Path
) -> None:
    opener = FakeOpener(DocSearchError("the viewer is broken", path=pdf))
    rig = Rig(tmp_path, copies=FakeCopies({pdf: 7}), active=_request(), opener=opener)

    rig.model.open_at_page(_hit(pdf, 1))

    assert rig.model.error == ERROR_ACTION


def test_a_new_success_clears_the_previous_error(rig: Rig, pdf: Path, tmp_path: Path) -> None:
    rig.model.open_at_page(_hit(tmp_path / "gone.pdf", 1))
    assert rig.model.error == ERROR_MOVED

    rig.model.copy_path(_hit(pdf, 1))

    assert rig.model.error is None


def test_subscribers_hear_every_outcome(rig: Rig, pdf: Path) -> None:
    heard: list[None] = []
    rig.model.subscribe(lambda: heard.append(None))

    rig.model.copy_path(_hit(pdf, 1))
    rig.model.print_file(_hit(pdf, 1))

    assert len(heard) == 2


def test_result_actions_run_the_chosen_hit_and_are_labelled_from_the_catalog(
    qtbot: QtBot, rig: Rig, pdf: Path
) -> None:
    catalog = load_catalog()
    catalog.set_language("en")
    actions = ResultActions(rig.model, catalog)

    labels = [action.text() for action in actions.entries()]
    assert labels == [
        "Open at page",
        "Show in folder",
        "Copy path",
        "Copy text",
        "Print",
        "Make searchable copy",
    ]

    actions.choose(_hit(pdf, 3))
    actions.open_page.trigger()
    actions.copy_path.trigger()

    assert rig.opener.opened == [(pdf, 3)]
    assert rig.clipboard.text == str(pdf)


def test_result_actions_do_nothing_without_a_chosen_hit(qtbot: QtBot, rig: Rig) -> None:
    actions = ResultActions(rig.model, load_catalog())

    actions.copy_path.trigger()

    assert rig.clipboard.text is None


def test_result_action_labels_follow_the_language(qtbot: QtBot, rig: Rig) -> None:
    catalog = load_catalog()
    actions = ResultActions(rig.model, catalog)

    catalog.set_language("en")
    english = actions.open_page.text()
    catalog.set_language("vi")
    vietnamese = actions.open_page.text()

    assert english == "Open at page"
    assert vietnamese != english


def test_double_click_on_a_row_opens_it_at_its_page(qtbot: QtBot, rig: Rig, pdf: Path) -> None:
    window = QMainWindow()
    qtbot.addWidget(window)
    results = ResultModel(lambda _generation, _page: None)
    results.reset(1)
    results.supply(results.generation, 1, (_hit(pdf, 5),))
    view = QListView(window)
    model = ResultListModel(results, window)
    view.setModel(model)
    wiring = ResultActionsView(window, view, model, rig.model, load_catalog())
    qtbot.addWidget(view)

    view.activated.emit(model.index(0, 0))

    assert rig.opener.opened == [(pdf, 5)]
    assert view.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
    wiring.dispose()


def test_export_is_an_action_with_its_catalog_label_and_no_toolbar(qtbot: QtBot, rig: Rig) -> None:
    catalog = load_catalog()
    catalog.set_language("en")
    window = QMainWindow()
    qtbot.addWidget(window)
    results = ResultModel(lambda _generation, _page: None)
    model = ResultListModel(results, window)
    view = QListView(window)
    wiring = ResultActionsView(window, view, model, rig.model, catalog)

    assert wiring.export_action.text() == "Export to Excel..."
    assert window.findChildren(QToolBar) == []
    wiring.dispose()
