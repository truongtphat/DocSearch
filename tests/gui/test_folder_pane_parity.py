"""Ticking a folder in the folder pane gives the results of the CLI ``--folder`` filter (M14-T09).

Set A is generated and indexed once for the module (the shared helpers of the parity suites). For
every subfolder of the set and the first golden queries, the CLI runs ``search --folder`` and the
folder pane's view model ticks the same folder; the ordered hits and the totals must be equal.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery
from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneViewModel
from docsearch.services.folder_tree import FolderTree
from docsearch.services.search import SearchService
from docsearch_testkit.golden_gen import build_golden
from tests.gui.parity_support import (
    Outcome,
    ParityCase,
    World,
    cli_outcome,
    index_set,
    make_model,
    read_model,
    use_index,
)
from tests.gui.test_parity import build_cases

pytestmark = pytest.mark.gui

CASES_PER_FOLDER = 3


@pytest.fixture(scope="module")
def _indexed(tmp_path_factory: pytest.TempPathFactory) -> World:
    """Set A generated and indexed once for the module, through the CLI ``index`` command."""
    indexed = index_set(tmp_path_factory.mktemp("folder_pane_parity"))
    queries: Sequence[GoldenQuery] = build_golden(indexed.root)
    return World(root=indexed.root, data_dir=indexed.data_dir, cases=build_cases(queries))


@pytest.fixture
def world(_indexed: World, monkeypatch: pytest.MonkeyPatch) -> World:
    """The module's index, with the app-data folder pointed at it for this test."""
    return use_index(_indexed, monkeypatch)


def _subfolders(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_dir())


def _ticked_outcome(service: SearchService, root: Path, folder: Path, case: ParityCase) -> Outcome:
    """The results after ticking ``folder`` in the pane, with the case's query typed."""
    search = make_model(service)
    search.set_query(case.text)
    search.set_types(())
    pane = FolderPaneViewModel(
        search=search,
        tree=FolderTree(),
        load=lambda: Settings(roots=(root,)),
        save_names=lambda names: None,
    )
    pane.tick(folder, True)
    return read_model(search, grouped=False)


def test_ticking_a_folder_gives_the_same_hits_as_the_cli_folder_filter(world: World) -> None:
    folders = _subfolders(world.root)
    assert folders, "set A has subfolders to tick"
    runner = CliRunner()
    service = SearchService(Settings())
    compared = 0
    with_hits = 0
    mismatches: list[str] = []
    for case in world.cases[:CASES_PER_FOLDER]:
        for folder in folders:
            relative = folder.relative_to(world.root).as_posix()
            folder_case = replace(case, case_id=f"{case.case_id}@{relative}", folder=relative)
            cli = cli_outcome(runner, world.root, folder_case)
            ticked = _ticked_outcome(service, world.root, folder, folder_case)
            compared += 1
            with_hits += int(ticked.total > 0)
            if cli != ticked:
                mismatches.append(folder_case.case_id)
    assert mismatches == [], f"{len(mismatches)} of {compared} differ"
    assert with_hits > 0, "some folder choice returns hits, so the comparison is not empty"
