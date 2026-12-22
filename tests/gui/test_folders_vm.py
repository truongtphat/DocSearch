"""FoldersViewModel: the Overview's folder rows and actions, with fakes and no Qt (M14-T14).

Add and remove go through a fresh SettingsViewModel on a fake config file, so the tests see the
saved list and the indexer restarts exactly as the Settings tab causes them.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import FolderStatus, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.platform.opener import VIEWER_EXPLORER
from docsearch.services.daemon import DaemonState
from docsearch.services.opening import OpenService
from tests.gui.search_fakes import english_catalog
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, Log

T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)


class FakeConfig:
    """The config file: ``load`` reads it, ``save`` replaces it (or fails when told to)."""

    def __init__(
        self,
        roots: tuple[Path, ...],
        *,
        fail_save: bool = False,
        names: tuple[tuple[str, str], ...] = (),
    ) -> None:
        self.settings = Settings(roots=roots, folder_names=names)
        self.fail_save = fail_save
        self.saves = 0

    def load(self) -> Settings:
        return self.settings

    def save(self, settings: Settings) -> None:
        if self.fail_save:
            raise ConfigError("cannot write config file")
        self.settings = settings
        self.saves += 1


class FakeReader:
    """Answers one row per root, or the ``fixed`` rows when the test gives them."""

    def __init__(self, fixed: tuple[FolderStatus, ...] | None = None) -> None:
        self.calls = 0
        self._fixed = fixed

    def folders(self, roots: tuple[Path, ...]) -> tuple[FolderStatus, ...]:
        self.calls += 1
        if self._fixed is not None:
            return self._fixed
        return tuple(
            FolderStatus(path=root, files=1, last_checked=None, online=True) for root in roots
        )


class FakeScan:
    def __init__(self) -> None:
        self.calls = 0

    def update_now(self) -> None:
        self.calls += 1


class FakeShell:
    """Keeps the observers of the shell state, so a test can emit one read."""

    def __init__(self) -> None:
        self._observers: list[Callable[[ShellState], None]] = []

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        self._observers.append(callback)
        return lambda: None

    def emit(self, last_run: RunSummary | None) -> None:
        report = StatusReport(indexed=True, last_run=last_run)
        state = ShellState(status=report, daemon=DaemonState.STOPPED)
        for observer in self._observers:
            observer(state)


class FakeFileOpener:
    def __init__(self) -> None:
        self.opened: list[Path] = []

    def open_at_page(self, path: Path, page: int) -> str:
        return VIEWER_EXPLORER

    def show_in_folder(self, path: Path) -> None:
        return None

    def open_folder(self, path: Path) -> None:
        self.opened.append(path)


class Harness:
    """A folders view model wired to the fakes; ``errors`` collects the ``done`` results."""

    def __init__(
        self, config: FakeConfig, catalog: Catalog, reader: FakeReader | None = None
    ) -> None:
        self.config = config
        self.log = Log()
        self.reader = FakeReader() if reader is None else reader
        self.scan = FakeScan()
        self.shell = FakeShell()
        self.platform = FakeFileOpener()
        self.errors: list[str | None] = []
        self.vm = FoldersViewModel(
            reader=self.reader,
            opener=OpenService(opener=self.platform),
            scan=self.scan,
            settings=self._settings,
            load=config.load,
            shell=self.shell,
            runner=run_now,
        )
        self._catalog = catalog

    def _settings(self) -> SettingsViewModel:
        """A fresh Settings view model on the config as it is now, like the container's factory."""
        return SettingsViewModel(
            base=self.config.load(),
            save=self.config.save,
            indexer=FakeIndexer(self.log),
            maintenance=FakeMaintenance(self.log),
            catalog=self._catalog,
            runner=run_now,
        )

    def done(self, error: str | None) -> None:
        self.errors.append(error)


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


@pytest.fixture
def first(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder one"
    folder.mkdir()
    return folder


@pytest.fixture
def second(tmp_path: Path) -> Path:
    folder = tmp_path / "Folder two"
    folder.mkdir()
    return folder


def test_add_saves_the_folder_and_restarts_the_indexer(
    catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first,))
    harness = Harness(config, catalog)

    harness.vm.add(second, harness.done)

    assert config.settings.roots == (first, second)
    assert harness.log.calls == ["stop", "start"]
    assert harness.errors == [None]


def test_add_refuses_a_missing_folder_and_saves_nothing(
    catalog: Catalog, first: Path, tmp_path: Path
) -> None:
    config = FakeConfig((first,))
    harness = Harness(config, catalog)

    harness.vm.add(tmp_path / "not there", harness.done)

    assert harness.errors == ["folder.missing"]
    assert config.saves == 0
    assert harness.log.calls == []


def test_add_refuses_a_folder_inside_a_watched_one(catalog: Catalog, first: Path) -> None:
    config = FakeConfig((first,))
    harness = Harness(config, catalog)
    inner = first / "inner"
    inner.mkdir()

    harness.vm.add(inner, harness.done)

    assert harness.errors == ["folder.nested"]
    assert config.saves == 0


def test_remove_saves_the_list_without_the_folder_and_deletes_no_file(
    catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first, second))
    harness = Harness(config, catalog)
    (second / "keep.txt").write_text("kept", encoding="utf-8")

    harness.vm.remove(second, harness.done)

    assert config.settings.roots == (first,)
    assert harness.errors == [None]
    assert (second / "keep.txt").read_text(encoding="utf-8") == "kept"


def test_a_failed_save_is_reported_and_the_list_is_kept(
    catalog: Catalog, first: Path, second: Path
) -> None:
    config = FakeConfig((first,), fail_save=True)
    harness = Harness(config, catalog)

    harness.vm.add(second, harness.done)

    assert harness.errors == ["settings.error.save"]
    assert config.settings.roots == (first,)
    assert harness.log.calls == []


def test_open_a_missing_folder_says_it_moved(catalog: Catalog, first: Path, tmp_path: Path) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    harness.vm.open(tmp_path / "gone", harness.done)

    assert harness.errors == ["error.moved"]
    assert harness.platform.opened == []


def test_open_an_existing_folder_asks_the_platform(catalog: Catalog, first: Path) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    harness.vm.open(first, harness.done)

    assert harness.platform.opened == [first]
    assert harness.errors == [None]


def test_rescan_starts_one_pass_over_all_folders(catalog: Catalog, first: Path) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    harness.vm.rescan()

    assert harness.scan.calls == 1


def test_rows_are_read_on_refresh_and_when_the_last_pass_changed(
    catalog: Catalog, first: Path
) -> None:
    harness = Harness(FakeConfig((first,)), catalog)
    run = RunSummary(kind=RunKind.MANUAL, started=T0, finished=T0)

    harness.vm.refresh()
    harness.shell.emit(last_run=None)
    assert harness.reader.calls == 1
    harness.shell.emit(last_run=run)
    assert harness.reader.calls == 2
    harness.shell.emit(last_run=run)
    assert harness.reader.calls == 2
    assert harness.vm.rows == (FolderStatus(path=first, files=1, last_checked=None, online=True),)


def test_a_saved_folder_change_reads_the_rows_again(
    catalog: Catalog, first: Path, second: Path
) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    harness.vm.add(second, harness.done)

    assert harness.reader.calls == 1
    assert {row.path for row in harness.vm.rows} == {first, second}


def test_a_refused_folder_change_reads_nothing(
    catalog: Catalog, first: Path, tmp_path: Path
) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    harness.vm.add(tmp_path / "not there", harness.done)

    assert harness.reader.calls == 0


def test_the_view_model_reads_nothing_before_it_is_refreshed(catalog: Catalog, first: Path) -> None:
    harness = Harness(FakeConfig((first,)), catalog)

    assert harness.reader.calls == 0
    assert harness.vm.rows == ()


def test_display_names_come_from_the_folder_names_setting(catalog: Catalog, first: Path) -> None:
    harness = Harness(FakeConfig((first,), names=((str(first), "Hợp đồng"),)), catalog)

    harness.vm.refresh()

    assert harness.vm.name_of(first) == "Hợp đồng"
