"""First-run wizard view model (M5-T08): folder rules, finish writes the config and starts reading.

The save function and the indexer are fakes. Folders are real temporary folders.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.source_folders import FOLDER_DUPLICATE, FOLDER_MISSING, FOLDER_NESTED
from docsearch.gui.viewmodels.wizard_vm import SAVE_FAILED_KEY, WizardViewModel, needs_wizard

pytestmark = pytest.mark.gui


class FakeIndexer:
    """Records the calls; never starts a process."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def start(self) -> None:
        self.calls.append("start")

    def stop(self) -> None:
        self.calls.append("stop")


class FakeSave:
    """Keeps every settings object the view model asked to write."""

    def __init__(self, fail: bool = False) -> None:
        self.saved: list[Settings] = []
        self._fail = fail

    def __call__(self, settings: Settings) -> None:
        if self._fail:
            raise ConfigError("cannot write config file")
        self.saved.append(settings)


@pytest.fixture
def folders(tmp_path: Path) -> dict[str, Path]:
    made = {
        "contracts": tmp_path / "Contracts",
        "archive": tmp_path / "Archive",
        "nested": tmp_path / "Contracts" / "2024",
    }
    for path in made.values():
        path.mkdir(parents=True)
    return made


def _vm(save: FakeSave, indexer: FakeIndexer, base: Settings | None = None) -> WizardViewModel:
    return WizardViewModel(base=base or Settings(), save=save, indexer=indexer)


def test_add_and_remove_folders(folders: dict[str, Path]) -> None:
    vm = _vm(FakeSave(), FakeIndexer())
    assert vm.can_finish is False
    assert vm.add(folders["contracts"]) is None
    assert vm.add(folders["archive"]) is None
    assert vm.roots == (folders["contracts"], folders["archive"])
    vm.remove(folders["contracts"])
    assert vm.roots == (folders["archive"],)
    assert vm.can_finish is True


def test_duplicate_folder_is_refused(folders: dict[str, Path]) -> None:
    vm = _vm(FakeSave(), FakeIndexer())
    vm.add(folders["contracts"])
    assert vm.add(folders["contracts"]) == FOLDER_DUPLICATE
    assert vm.roots == (folders["contracts"],)


def test_nested_folder_is_refused_in_both_directions(folders: dict[str, Path]) -> None:
    vm = _vm(FakeSave(), FakeIndexer())
    vm.add(folders["contracts"])
    assert vm.add(folders["nested"]) == FOLDER_NESTED
    other = _vm(FakeSave(), FakeIndexer())
    other.add(folders["nested"])
    assert other.add(folders["contracts"]) == FOLDER_NESTED
    assert vm.roots == (folders["contracts"],)


def test_missing_folder_is_refused(tmp_path: Path) -> None:
    vm = _vm(FakeSave(), FakeIndexer())
    assert vm.add(tmp_path / "does-not-exist") == FOLDER_MISSING
    assert vm.roots == ()


def test_finish_without_folders_writes_nothing_and_starts_nothing() -> None:
    save = FakeSave()
    indexer = FakeIndexer()
    assert _vm(save, indexer).finish() is False
    assert save.saved == []
    assert indexer.calls == []


def test_finish_writes_folders_through_save_and_starts_indexer(folders: dict[str, Path]) -> None:
    save = FakeSave()
    indexer = FakeIndexer()
    base = Settings(workers=3, ocr_dpi=200)
    vm = _vm(save, indexer, base)
    vm.add(folders["contracts"])
    vm.add(folders["archive"])
    assert vm.finish() is True
    assert len(save.saved) == 1
    written = save.saved[0]
    assert written.roots == (folders["contracts"], folders["archive"])
    assert written.workers == 3
    assert written.ocr_dpi == 200
    assert indexer.calls == ["start"]


def test_failed_save_starts_nothing_and_reports_the_key(folders: dict[str, Path]) -> None:
    indexer = FakeIndexer()
    vm = _vm(FakeSave(fail=True), indexer)
    vm.add(folders["contracts"])
    assert vm.finish() is False
    assert vm.error == SAVE_FAILED_KEY
    assert indexer.calls == []


def test_needs_wizard_without_folders_or_index() -> None:
    with_folders = Settings(roots=(Path("D:/Contracts"),))
    assert needs_wizard(Settings(), index_exists=True) is True
    assert needs_wizard(with_folders, index_exists=False) is True
    assert needs_wizard(with_folders, index_exists=True) is False
