"""Folder removal end to end (M14-T24): real files, real indexing runs, the search service."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.search_spec import FilterSpec, MatchType, SearchMode
from docsearch.index.migrate import open_migrated_index
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from tests.integration.indexing_support import write_pdf
from tests.unit.services.removal_support import make_service

ALL_MODES = tuple(SearchMode)


class Desk:
    """Two watched folders with one PDF each, indexed by a real run."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "index.db"
        self.gone, self.kept = tmp_path / "Hồ sơ", tmp_path / "Hồ sơ 2"
        for folder in (self.gone, self.kept):
            folder.mkdir()
            write_pdf(folder / f"{folder.name}.pdf", ["Hop dong mua ban so 12"])
        self.removal, _spy = make_service(tmp_path, lambda: open_migrated_index(self.db))
        self.index((self.gone, self.kept))

    def index(self, watched: tuple[Path, ...], run: tuple[Path, ...] | None = None) -> None:
        service = IndexingService(
            Settings(roots=watched),
            connect=lambda: open_migrated_index(self.db),
            removal=self.removal,
        )
        service.run(RunKind.MANUAL, roots=run)

    def found(self, mode: SearchMode = SearchMode.NORMAL) -> set[Path]:
        result = self._search().search("hop dong", mode=mode, match=MatchType.ALL)
        return {hit.file_path.parent for hit in result.hits}

    def browsed(self) -> set[Path]:
        result = self._search().browse_hits("", filters=FilterSpec(kinds=("pdf",)))
        return {hit.file_path.parent for hit in result.hits}

    def _search(self) -> SearchService:
        return SearchService(Settings(), connect=lambda: open_migrated_index(self.db))


@pytest.fixture
def desk(tmp_path: Path) -> Desk:
    return Desk(tmp_path)


def test_no_search_shows_the_removed_folder(desk: Desk) -> None:
    before = {mode: desk.found(mode) for mode in ALL_MODES}
    assert before[SearchMode.NORMAL] == {desk.gone, desk.kept}

    desk.removal.remove((desk.gone,), (desk.kept,))

    for mode in ALL_MODES:
        assert desk.found(mode) == before[mode] - {desk.gone}
    assert desk.browsed() == {desk.kept}


def test_the_next_run_finishes_an_interrupted_removal(desk: Desk) -> None:
    desk.removal.request((desk.gone,))

    desk.index((desk.kept,))

    assert desk.found() == {desk.kept}


def test_a_run_without_the_folder_removes_nothing(desk: Desk) -> None:
    desk.index((desk.gone, desk.kept), run=(desk.kept,))
    desk.index((desk.kept,))  # a config edited by hand

    assert desk.found() == {desk.gone, desk.kept}


def test_adding_the_folder_again_finds_its_documents(desk: Desk) -> None:
    desk.removal.remove((desk.gone,), (desk.kept,))

    desk.index((desk.gone, desk.kept))

    assert desk.found() == {desk.gone, desk.kept}
