"""The folder pane's view model (M14-T09): one folder at a time, tick and untick rules, the lazy
children, display names saved through the saver, and the change notices. No Qt here."""

from __future__ import annotations

from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.services.folder_tree import FolderTree
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

ROOT = Path("D:/Papers/Work")
CONTRACTS = ROOT / "Hợp đồng"
ARCHIVE = ROOT / "Archive"


class Saver:
    """Records every names list the view model saves; ``fail`` makes the saver refuse."""

    def __init__(self, *, fail: bool = False) -> None:
        self.saved: list[tuple[tuple[str, str], ...]] = []
        self.fail = fail

    def __call__(self, names: tuple[tuple[str, str], ...]) -> None:
        if self.fail:
            raise ConfigError("cannot write config file", path=None)
        self.saved.append(names)


def make_search_model(service: FakeSearchService) -> SearchViewModel:
    """A search view model that runs its searches at once, over the fake service."""
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=sync_runner,
    )


def _pane(
    *, names: tuple[tuple[str, str], ...] = (), saver: Saver | None = None
) -> FolderPaneViewModel:
    settings = Settings(roots=(ROOT,), folder_names=names)
    return FolderPaneViewModel(
        search=make_search_model(FakeSearchService()),
        tree=FolderTree(),
        load=lambda: settings,
        save_names=saver or Saver(),
    )


def test_roots_and_labels_come_from_the_settings() -> None:
    pane = _pane(names=((str(ROOT), "Office"),))
    assert pane.roots == (ROOT,)
    assert pane.label(ROOT).text == "Office"
    assert pane.label(CONTRACTS).text == "Hợp đồng"


def test_selection_starts_as_all_folders() -> None:
    pane = _pane()
    assert pane.selected is None


def test_ticking_a_folder_selects_it_and_searches_in_it() -> None:
    service = FakeSearchService()
    pane = FolderPaneViewModel(
        search=_typed_search(service),
        tree=FolderTree(),
        load=lambda: Settings(roots=(ROOT,)),
        save_names=Saver(),
    )
    pane.tick(CONTRACTS, True)
    assert pane.selected == CONTRACTS
    assert service.calls[-1].filters is not None
    assert service.calls[-1].filters.folder == str(CONTRACTS)


def _typed_search(service: FakeSearchService) -> SearchViewModel:
    search = make_search_model(service)
    search.set_query("hop dong")
    return search


def test_only_one_folder_is_selected_at_a_time() -> None:
    pane = _pane()
    pane.tick(CONTRACTS, True)
    pane.tick(ARCHIVE, True)
    assert pane.selected == ARCHIVE


def test_unticking_the_selected_folder_clears_the_choice() -> None:
    pane = _pane()
    pane.tick(CONTRACTS, True)
    pane.tick(CONTRACTS, False)
    assert pane.selected is None


def test_unticking_another_folder_keeps_the_selection() -> None:
    pane = _pane()
    pane.tick(CONTRACTS, True)
    pane.tick(ARCHIVE, False)
    assert pane.selected == CONTRACTS


def test_all_folders_clears_the_choice() -> None:
    pane = _pane()
    pane.tick(CONTRACTS, True)
    pane.tick(None, True)
    assert pane.selected is None


def test_selecting_the_same_folder_again_does_not_search_again() -> None:
    service = FakeSearchService()
    pane = FolderPaneViewModel(
        search=_typed_search(service),
        tree=FolderTree(),
        load=lambda: Settings(roots=(ROOT,)),
        save_names=Saver(),
    )
    pane.tick(CONTRACTS, True)
    searches = len(service.calls)
    pane.select(CONTRACTS)
    assert len(service.calls) == searches


def test_children_are_the_subfolders_of_a_folder(tmp_path: Path) -> None:
    (tmp_path / "2024").mkdir()
    settings = Settings(roots=(tmp_path,))
    pane = FolderPaneViewModel(
        search=make_search_model(FakeSearchService()),
        tree=FolderTree(),
        load=lambda: settings,
        save_names=Saver(),
    )
    assert pane.children(tmp_path) == (tmp_path / "2024",)


def test_rename_saves_the_name_and_notifies() -> None:
    saver = Saver()
    pane = _pane(saver=saver)
    seen: list[str] = []
    pane.subscribe(lambda: seen.append("changed"))

    assert pane.rename(ROOT, "Office") is True

    assert saver.saved == [((str(ROOT), "Office"),)]
    assert pane.label(ROOT).text == "Office"
    assert seen


def test_renaming_again_replaces_the_old_name() -> None:
    saver = Saver()
    pane = _pane(names=((str(ROOT), "Old"),), saver=saver)
    pane.rename(ROOT, "New")
    assert saver.saved == [((str(ROOT), "New"),)]


def test_reset_removes_the_name() -> None:
    saver = Saver()
    pane = _pane(names=((str(ROOT), "Office"),), saver=saver)
    pane.rename(ROOT, None)
    assert saver.saved == [()]
    assert pane.label(ROOT).text == "Work"


def test_a_blank_name_is_the_same_as_reset() -> None:
    saver = Saver()
    pane = _pane(saver=saver)
    pane.rename(ROOT, "   ")
    assert saver.saved == [()]


def test_a_refused_save_keeps_the_old_name() -> None:
    pane = _pane(names=((str(ROOT), "Office"),), saver=Saver(fail=True))
    assert pane.rename(ROOT, "New") is False
    assert pane.label(ROOT).text == "Office"


def test_refresh_reads_the_settings_again() -> None:
    settings = {"value": Settings(roots=(ROOT,))}
    pane = FolderPaneViewModel(
        search=make_search_model(FakeSearchService()),
        tree=FolderTree(),
        load=lambda: settings["value"],
        save_names=Saver(),
    )
    settings["value"] = Settings(roots=(ARCHIVE,))
    assert pane.roots == (ROOT,)
    pane.refresh()
    assert pane.roots == (ARCHIVE,)


def test_the_pane_is_notified_when_the_selection_changes() -> None:
    pane = _pane()
    seen: list[str] = []
    pane.subscribe(lambda: seen.append("changed"))
    pane.tick(CONTRACTS, True)
    assert seen
