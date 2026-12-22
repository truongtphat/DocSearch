"""Folder removals that overlap in time, on real threads as in the app (M14-T24)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.settings_outcome import RemovalOutcome
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.index.control import pending_removals
from tests.gui.search_fakes import english_catalog
from tests.gui.test_folder_removal_vm import ConfigFile, RecordingRemoval
from tests.gui.test_settings_vm import FakeMaintenance, Log
from tests.unit.services.removal_support import add_file, add_root, fts_hits, open_index

WAIT_S = 20


class Threads:
    """A runner on real threads; the result is delivered on the worker, which is enough here."""

    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=3)
        self.jobs: list[Future[None]] = []

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        self.jobs.append(self._pool.submit(lambda: done(work())))

    def wait(self) -> None:
        for job in self.jobs:
            job.result(timeout=WAIT_S)
        self._pool.shutdown()


class SlowIndexer:
    """The first ``stop`` waits until the test lets it go. Counts starts during a removal."""

    def __init__(self) -> None:
        self.stopping = threading.Event()
        self.go = threading.Event()
        self.calls: list[str] = []

    def stop(self) -> None:
        self.calls.append("stop")
        self.stopping.set()
        assert self.go.wait(WAIT_S)

    def start(self) -> None:
        self.calls.append("start")


class BusyOnce(RecordingRemoval):
    """The first mark fails, as with a locked index."""

    def request(self, folders: Sequence[Path]) -> None:
        if self.requests == 0:
            self.requests += 1
            raise OSError("busy")
        super().request(folders)


class Rig:
    """Folders A and B (one document each) in a real index, and the parts the app shares."""

    def __init__(self, tmp_path: Path, removal: RecordingRemoval | None = None) -> None:
        self.index = open_index(tmp_path)
        self.a, self.b = tmp_path / "docs" / "A", tmp_path / "docs" / "B"
        for folder in (self.a, self.b):
            add_file(self.index, add_root(self.index, folder), folder / "x.pdf", text="zebra")
        self.config = ConfigFile((self.a, self.b))
        self.removal = RecordingRemoval(tmp_path, fail=False) if removal is None else removal
        self.indexer = SlowIndexer()
        self.threads = Threads()
        self.results: list[RemovalOutcome] = []

    def wait_until_marked(self, count: int) -> None:
        deadline = time.monotonic() + WAIT_S
        while len(pending_removals(self.index)) < count:
            assert time.monotonic() < deadline
            time.sleep(0.01)

    def save(self, edit: Callable[[SettingsViewModel], object]) -> None:
        vm = SettingsViewModel(
            base=self.config.load(),
            save=self.config.save,
            indexer=self.indexer,
            maintenance=FakeMaintenance(Log()),
            catalog=english_catalog(),
            runner=self.threads,
            schedule=None,
            removal=self.removal,
            load=self.config.load,
        )
        edit(vm)
        assert vm.apply(self.results.append).error is None


def test_a_second_removal_during_the_first_is_not_lost(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.save(lambda vm: vm.remove_root(rig.a))
    assert rig.indexer.stopping.wait(WAIT_S)

    rig.save(lambda vm: vm.remove_root(rig.b))
    rig.wait_until_marked(2)  # the first removal now meets the mark of the second
    rig.indexer.go.set()
    rig.threads.wait()

    assert fts_hits(rig.index, "zebra") == 0
    assert sum(result.files for result in rig.results) == 2
    assert not any(result.failed for result in rig.results)
    assert rig.indexer.calls == ["stop", "start", "stop", "start"]


def test_a_folder_added_again_before_the_removal_ran_keeps_its_documents(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.save(lambda vm: vm.remove_root(rig.a))
    assert rig.indexer.stopping.wait(WAIT_S)

    rig.config.save(Settings(roots=(rig.b, rig.a)))
    rig.indexer.go.set()
    rig.threads.wait()

    assert fts_hits(rig.index, "zebra") == 2


def test_a_busy_index_is_marked_again_and_the_indexer_restarts(tmp_path: Path) -> None:
    rig = Rig(tmp_path, BusyOnce(tmp_path, fail=False))
    rig.indexer.go.set()

    rig.save(lambda vm: vm.remove_root(rig.a))
    rig.threads.wait()

    assert fts_hits(rig.index, "zebra") == 1
    assert rig.results == [RemovalOutcome(folders=(rig.a,), files=1)]
    assert rig.indexer.calls == ["stop", "start"]
