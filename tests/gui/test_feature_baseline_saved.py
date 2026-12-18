"""Feature baseline, part 2 (M14-T23): saved searches, export to Excel, result row actions.

Each test drives one row of the M14 feature map through the view models and services. The actions
test uses the fakes of ``test_actions`` in place of a real opener, shell and clipboard.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from openpyxl import load_workbook

from docsearch.accuracy.golden import GoldenQuery
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.search_contract import SearchRequest
from docsearch.search.query import SearchMode
from docsearch.services.export import DEFAULT_LIMIT
from docsearch.services.status import default_index_exists
from tests.gui.baseline_locators import locate
from tests.gui.baseline_support import first_hit_case, golden, indexed, world  # noqa: F401 - pytest fixtures and helpers from baseline_support
from tests.gui.parity_support import (
    World,
    read_model,
    view_model_outcome,
)
from tests.gui.search_fakes import (
    FakeStatusSource,
    english_catalog,
)
from tests.gui.test_actions import (
    FakeActiveSearch,
    FakeClipboard,
    FakeCopies,
    FakeOpener,
    FakeShell,
)

pytestmark = pytest.mark.gui

SearchService = locate("search_service")


pytestmark = pytest.mark.gui


ExportService = locate("export_excel")


SavedSearchService = locate("saved_search_service")


SavedSearchesViewModel = locate("saved_searches_vm")


SearchViewModel = locate("search_vm")


ActionsViewModel = locate("result_actions")


OpenService = locate("open_service")


RESULT_ROW_PAGE = 4


def test_saved_and_recent_searches(indexed: World, golden: tuple[GoldenQuery, ...]) -> None:  # noqa: F811 - pytest fixture from baseline_support
    case = first_hit_case(golden, indexed.root)
    store = SavedSearchService()
    search = SearchViewModel(
        service=SearchService(Settings()),
        status=FakeStatusSource(),
        index_exists=default_index_exists,
        catalog=english_catalog(),
        runner=run_now,
        recent=store,
    )
    lists = SavedSearchesViewModel(
        service=store, search=search, index_exists=default_index_exists, runner=run_now
    )
    search.set_query(case.text)
    search.run()
    first = read_model(search, grouped=False)

    lists.refresh()
    assert [entry.query for entry in lists.recent] == [case.text]

    lists.save_current("Baseline search")
    assert [entry.name for entry in lists.saved] == ["Baseline search"]
    saved_id = lists.saved[0].id

    lists.rename(saved_id, "Renamed search")
    assert [entry.name for entry in lists.saved] == ["Renamed search"]

    search.set_query("")
    search.run()
    lists.rerun(saved_id)
    assert search.query == case.text
    assert read_model(search, grouped=False) == first

    lists.delete(saved_id)
    assert lists.saved == ()
    assert [entry.query for entry in lists.recent] == [case.text]


def test_saved_search_made_before_m14_reruns(
    indexed: World,  # noqa: F811 - pytest fixture from baseline_support
    golden: tuple[GoldenQuery, ...],  # noqa: F811 - pytest fixture from baseline_support
) -> None:
    """A saved search stored by the current code (an index.db row) reruns with the same results
    after a restart: a new service instance and a new view model read the stored row."""
    case = first_hit_case(golden, indexed.root)
    saved_id = SavedSearchService().save("Before M14", case.text, SearchMode.NORMAL, None)

    search = SearchViewModel(
        service=SearchService(Settings()),
        status=FakeStatusSource(),
        index_exists=default_index_exists,
        catalog=english_catalog(),
        runner=run_now,
    )
    lists = SavedSearchesViewModel(
        service=SavedSearchService(),
        search=search,
        index_exists=default_index_exists,
        runner=run_now,
    )
    lists.refresh()
    entry = next(item for item in lists.saved if item.id == saved_id)
    assert entry.query == case.text
    assert entry.mode is SearchMode.NORMAL

    lists.rerun(saved_id)
    expected = view_model_outcome(SearchService(Settings()), indexed.root, case)
    assert read_model(search, grouped=False) == expected


def test_export_excel(indexed: World, golden: tuple[GoldenQuery, ...], tmp_path: Path) -> None:  # noqa: F811 - pytest fixture from baseline_support
    case = first_hit_case(golden, indexed.root)
    service = SearchService(Settings())
    hits = view_model_outcome(service, indexed.root, case).total
    assert 0 < hits <= DEFAULT_LIMIT

    target = tmp_path / "baseline-results.xlsx"
    written = ExportService(service).export_xlsx(case.text, target)

    assert written == hits
    workbook = load_workbook(target, read_only=True)
    try:
        sheet = workbook.active
        assert sheet is not None
        assert sum(1 for _ in sheet.iter_rows(min_row=2, values_only=True)) == hits
    finally:
        workbook.close()


def test_export_from_the_results_menu_writes_the_shown_rows(
    indexed: World,  # noqa: F811 - pytest fixture from baseline_support
    golden: tuple[GoldenQuery, ...],  # noqa: F811 - pytest fixture from baseline_support
    tmp_path: Path,
) -> None:
    """The results header's Export (the actions view model) writes the rows of the shown search."""
    case = first_hit_case(golden, indexed.root)
    service = SearchService(Settings())
    hits = view_model_outcome(service, indexed.root, case).total
    request = SearchRequest(text=case.text, mode=SearchMode.NORMAL, filters=None)
    model = ActionsViewModel(
        opening=OpenService(opener=FakeOpener(), cache_path=lambda: tmp_path / "cache.json"),
        shell=FakeShell(),
        copies=FakeCopies({}),
        export=ExportService(service),
        clipboard=FakeClipboard(),
        runner=run_now,
        search=FakeActiveSearch(request),
    )
    target = tmp_path / "menu-results.xlsx"

    model.export(target)

    assert model.error is None
    assert model.notice is not None
    assert model.notice.count == hits
    assert target.is_file()


def _hit(path: Path, page: int) -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=page,
        snippet="Doan trich ngan",
        highlights=((0, 5),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


@dataclass(frozen=True, slots=True)
class ActionRig:
    """The result actions view model and the fakes behind it."""

    model: ActionsViewModel
    opener: FakeOpener
    shell: FakeShell
    clipboard: FakeClipboard
    copies: FakeCopies
    pdf: Path


@pytest.fixture
def action_rig(tmp_path: Path) -> ActionRig:
    pdf = tmp_path / "Hop dong.pdf"
    pdf.write_bytes(b"%PDF-1.4 fictional")
    opener = FakeOpener()
    shell = FakeShell()
    clipboard = FakeClipboard()
    copies = FakeCopies({pdf: 7})
    model = ActionsViewModel(
        opening=OpenService(opener=opener, cache_path=lambda: tmp_path / "cache.json"),
        shell=shell,
        copies=copies,
        export=ExportService(SearchService(Settings())),
        clipboard=clipboard,
        runner=run_now,
        search=FakeActiveSearch(SearchRequest(text="tong", mode=SearchMode.NORMAL, filters=None)),
    )
    return ActionRig(model, opener, shell, clipboard, copies, pdf)


def test_result_row_actions(action_rig: ActionRig) -> None:
    model = action_rig.model
    pdf = action_rig.pdf

    model.open_at_page(_hit(pdf, RESULT_ROW_PAGE))
    assert action_rig.opener.opened == [(pdf, RESULT_ROW_PAGE)]

    model.show_in_folder(_hit(pdf, 1))
    assert action_rig.opener.shown == [pdf]

    model.copy_path(_hit(pdf, 1))
    assert action_rig.clipboard.text == str(pdf)

    model.copy_text(_hit(pdf, 1))
    assert action_rig.clipboard.text == "Doan trich ngan"

    model.print_file(_hit(pdf, 1))
    assert action_rig.shell.printed == [pdf]

    model.make_searchable_copy(_hit(pdf, 1))
    assert action_rig.copies.ensured == [7]
    assert action_rig.shell.revealed == [action_rig.copies.copy_path]
    assert model.error is None
