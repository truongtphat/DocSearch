"""Removing a watched folder from the Overview or Settings takes its documents out (M14-T24).

No Qt. The removal service is the real one on a temporary index; the config, the indexer and the
maintenance are the fakes of the Settings tests. The index is never the real data folder.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.domain.status import FolderStatus
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.settings_outcome import RemovalOutcome
from docsearch.gui.viewmodels.settings_rules import ERROR_SAVE
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.services.folder_removal import FolderRemovalService, RemovalReport
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, Log
from tests.unit.services.removal_support import (
    CrashError,
    add_file,
    add_root,
    fixed_clock,
    fts_hits,
    open_index,
    snapshot,
)


class ConfigFile:
    """The config file: ``load`` reads it, ``save`` replaces it (or fails when told to)."""

    def __init__(self, roots: tuple[Path, ...], *, fail_save: bool = False) -> None:
        self.settings = Settings(roots=roots)
        self.fail_save = fail_save

    def load(self) -> Settings:
        return self.settings

    def save(self, settings: Settings) -> None:
        if self.fail_save:
            raise ConfigError("cannot write config file")
        self.settings = settings


class NoopPruner:
    """The copy clean-up: nothing to prune in these tests."""

    def prune_orphans(self) -> int:
        return 0


class NoopPreview:
    """The preview cache: nothing cached in these tests."""

    def forget(self, path: Path) -> None:
        """Nothing to forget."""


class RecordingRemoval(FolderRemovalService):
    """The real removal service on the index at ``tmp_path``; counts requests, and ``fail``
    makes ``finish`` raise, as a crash of the removal would."""

    def __init__(self, tmp_path: Path, *, fail: bool) -> None:
        super().__init__(
            connect=lambda: open_index(tmp_path),
            index_exists=lambda: True,
            clock=fixed_clock,
            copies=NoopPruner(),
            preview=NoopPreview(),
        )
        self._fail = fail
        self.requests = 0

    def request(self, folders: Sequence[Path]) -> None:
        self.requests += 1
        super().request(folders)

    def finish(self, kept: Sequence[Path]) -> RemovalReport:
        if self._fail:
            raise CrashError("removal interrupted")
        return super().finish(kept)


class FakeReader:
    """One row per root, as the Overview reads them."""

    def folders(self, roots: tuple[Path, ...]) -> tuple[FolderStatus, ...]:
        return tuple(FolderStatus(path=r, files=1, last_checked=None, online=True) for r in roots)


class FakeShell:
    """The shell's subscription: nothing changes in these tests."""

    def subscribe(self, callback: Callable[[object], None]) -> Callable[[], None]:
        return lambda: None


class FakeOpener:
    def open_folder(self, path: Path) -> None:
        """Not used by removal."""


class FakeScan:
    def update_now(self) -> None:
        """Not used by removal."""


class _Rig:
    """One temporary index, one config file, one removal service, one indexer fake."""

    def __init__(
        self,
        tmp_path: Path,
        roots: tuple[Path, ...],
        *,
        fail_save: bool = False,
        fail_removal: bool = False,
    ) -> None:
        tmp_path.mkdir(parents=True, exist_ok=True)
        self.index = open_index(tmp_path)
        self.config = ConfigFile(roots, fail_save=fail_save)
        self.log = Log()
        self.removal = RecordingRemoval(tmp_path, fail=fail_removal)

    def settings_vm(self) -> SettingsViewModel:
        return SettingsViewModel(
            base=self.config.load(),
            save=self.config.save,
            indexer=FakeIndexer(self.log),
            maintenance=FakeMaintenance(self.log),
            catalog=english_catalog(),
            runner=run_now,
            schedule=None,
            removal=self.removal,
        )

    def folders_vm(self, after: Callable[[], None] | None = None) -> FoldersViewModel:
        return FoldersViewModel(
            reader=FakeReader(),
            opener=FakeOpener(),
            scan=FakeScan(),
            settings=self.settings_vm,
            load=self.config.load,
            shell=FakeShell(),
            runner=run_now,
            after_removal=after,
        )

    def seed(self, folder: Path, names: tuple[str, ...]) -> None:
        root = add_root(self.index, folder)
        for name in names:
            add_file(self.index, root, folder / name, text="zebra")


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    return tmp_path / "docs"


def _rig(
    tmp_path: Path, docs: Path, *, fail_save: bool = False, fail_removal: bool = False
) -> _Rig:
    rig = _Rig(tmp_path, (docs / "A", docs / "B"), fail_save=fail_save, fail_removal=fail_removal)
    rig.seed(docs / "A", ("one.pdf", "two.pdf"))
    rig.seed(docs / "B", ("keep.pdf",))
    return rig


def test_removing_from_settings_takes_the_documents_out_and_keeps_the_others(
    tmp_path: Path, docs: Path
) -> None:
    rig = _rig(tmp_path, docs)
    vm = rig.settings_vm()
    vm.remove_root(docs / "A")
    delivered: list[RemovalOutcome] = []

    outcome = vm.apply(delivered.append)

    assert outcome.removed == (docs / "A",)
    assert delivered == [RemovalOutcome(folders=(docs / "A",), files=2)]
    assert rig.config.settings.roots == (docs / "B",)
    assert fts_hits(rig.index, "zebra") == 1
    assert rig.log.calls == ["stop", "start"]


def test_failed_save_requests_no_removal_and_deletes_nothing(tmp_path: Path, docs: Path) -> None:
    rig = _rig(tmp_path, docs, fail_save=True)
    before = snapshot(rig.index)
    vm = rig.settings_vm()
    vm.remove_root(docs / "A")

    outcome = vm.apply()

    assert outcome.error == ERROR_SAVE
    assert rig.removal.requests == 0
    assert snapshot(rig.index) == before
    assert rig.log.calls == []


def test_indexer_starts_again_when_the_removal_raises(tmp_path: Path, docs: Path) -> None:
    rig = _rig(tmp_path, docs, fail_removal=True)
    vm = rig.settings_vm()
    vm.remove_root(docs / "A")
    delivered: list[RemovalOutcome] = []

    vm.apply(delivered.append)

    assert rig.log.calls == ["stop", "start"]
    assert delivered == [RemovalOutcome(folders=(docs / "A",), failed=True)]


def test_two_quick_removals_both_complete(tmp_path: Path, docs: Path) -> None:
    rig = _rig(tmp_path, docs)
    overview = rig.folders_vm()
    results: list[RemovalOutcome] = []

    overview.remove(docs / "A", on_removed=results.append)
    overview.remove(docs / "B", on_removed=results.append)

    assert [outcome.files for outcome in results] == [2, 1]
    assert rig.config.settings.roots == ()
    assert fts_hits(rig.index, "zebra") == 0
    assert rig.log.calls == ["stop", "start", "stop", "start"]


def test_overview_and_settings_leave_the_same_rows(tmp_path: Path, docs: Path) -> None:
    overview_dir = tmp_path / "overview"
    settings_dir = tmp_path / "settings"
    overview_rig = _rig(overview_dir, docs)
    settings_rig = _rig(settings_dir, docs)
    overview_rig.folders_vm().remove(docs / "A")
    settings_vm = settings_rig.settings_vm()
    settings_vm.remove_root(docs / "A")
    settings_vm.apply()

    assert snapshot(overview_rig.index) == snapshot(settings_rig.index)


def test_the_result_refreshes_the_rows_and_the_search_folder_pane(
    tmp_path: Path, docs: Path
) -> None:
    rig = _rig(tmp_path, docs)
    calls: list[str] = []
    overview = rig.folders_vm(after=lambda: calls.append("pane"))
    delivered: list[RemovalOutcome] = []

    overview.remove(docs / "A", on_removed=delivered.append)

    assert calls == ["pane"]
    assert delivered == [RemovalOutcome(folders=(docs / "A",), files=2)]
    assert [row.path for row in overview.rows] == [docs / "B"]


def test_a_refused_removal_is_reported_and_changes_nothing(tmp_path: Path, docs: Path) -> None:
    rig = _rig(tmp_path, docs, fail_save=True)
    before = snapshot(rig.index)
    errors: list[str | None] = []

    rig.folders_vm().remove(docs / "A", done=errors.append)

    assert errors == [ERROR_SAVE]
    assert snapshot(rig.index) == before
