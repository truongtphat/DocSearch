"""Folder watcher (M6-T02): debouncer, watcher with a fake observer, daemon hits, real folders.

Only the real-folder test waits on the clock; the other tests inject a fake clock and fake
observers, so they need no real waiting. Test folders and file names are synthetic.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from watchdog.events import (
    FileCreatedEvent,
    FileDeletedEvent,
    FileMovedEvent,
    FileSystemEventHandler,
)

from docsearch.common.fs import to_os_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.scanning.watcher import Debouncer, FolderWatcher
from docsearch.services.daemon import (
    DaemonConfig,
    IndexerDaemon,
    build_watcher,
    request_stop,
)


class FakeClock:
    """A monotonic clock the test sets by hand."""

    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class FakeObserver:
    """Records what the watcher asked of it. ``handler`` is what watchdog would call."""

    def __init__(self) -> None:
        self.handler: FileSystemEventHandler | None = None
        self.path: str | None = None
        self.recursive: bool | None = None
        self.started = False
        self.stopped = False

    def schedule(self, handler: FileSystemEventHandler, path: str, *, recursive: bool) -> object:
        self.handler = handler
        self.path = path
        self.recursive = recursive
        return None

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def join(self) -> None:
        return None


class FakeFactory:
    """Creates fake observers and keeps every one of them."""

    def __init__(self) -> None:
        self.created: list[FakeObserver] = []

    def __call__(self) -> FakeObserver:
        observer = FakeObserver()
        self.created.append(observer)
        return observer


def test_debouncer_burst_is_due_once_after_the_quiet_period() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=3.0, clock=clock)
    root = Path("roots/one")
    for step in range(10):  # ten touches, the last at t = 2.25
        clock.now = step * 0.25
        debouncer.touch(root)

    clock.now = 5.0  # 2.75 s after the last touch: still busy
    assert debouncer.due() == frozenset()
    clock.now = 5.25  # exactly 3.0 s quiet
    assert debouncer.due() == frozenset({root})
    assert debouncer.due() == frozenset()  # a due root is handed out once


def test_debouncer_keeps_roots_apart() -> None:
    clock = FakeClock()
    debouncer = Debouncer(quiet_seconds=3.0, clock=clock)
    debouncer.touch(Path("roots/one"))
    clock.now = 2.0
    debouncer.touch(Path("roots/two"))
    clock.now = 3.0
    assert debouncer.due() == frozenset({Path("roots/one")})
    clock.now = 5.0
    assert debouncer.due() == frozenset({Path("roots/two")})


def test_event_of_any_type_makes_its_root_due_after_quiet(tmp_path: Path) -> None:
    clock = FakeClock()
    factory = FakeFactory()
    root = tmp_path / "source"
    root.mkdir()
    watcher = FolderWatcher([root], quiet_seconds=3.0, observer_factory=factory, clock=clock)

    watcher.start()
    observer = factory.created[0]
    assert observer.started is True
    assert observer.recursive is True
    assert observer.path == to_os_path(root)

    assert observer.handler is not None  # the handler is what watchdog would call
    observer.handler.on_any_event(FileCreatedEvent(str(root / "new.txt")))
    observer.handler.on_any_event(FileDeletedEvent(str(root / "old.txt")))
    observer.handler.on_any_event(FileMovedEvent(str(root / "a.txt"), str(root / "b.txt")))
    clock.now = 1.0
    assert watcher.take_due() == frozenset()
    clock.now = 4.0
    assert watcher.take_due() == frozenset({root})


def test_missing_root_does_not_raise_and_is_attached_after_it_appears(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clock = FakeClock()
    factory = FakeFactory()
    root = tmp_path / "later"
    watcher = FolderWatcher([root], observer_factory=factory, clock=clock)

    with caplog.at_level(logging.WARNING, logger="docsearch.scanning.watcher"):
        watcher.start()
        clock.now = 30.0
        assert watcher.take_due() == frozenset()  # retry is due only every 60 s
    assert factory.created == []
    assert "root unavailable" in caplog.text
    assert str(root) in caplog.text

    root.mkdir()
    clock.now = 61.0
    assert watcher.take_due() == frozenset()
    assert len(factory.created) == 1
    assert factory.created[0].started is True


def test_root_going_offline_is_detached_and_recovers(tmp_path: Path) -> None:
    clock = FakeClock()
    factory = FakeFactory()
    root = tmp_path / "flaky"
    root.mkdir()
    watcher = FolderWatcher([root], observer_factory=factory, clock=clock)
    watcher.start()
    first = factory.created[0]

    root.rmdir()
    clock.now = 61.0
    assert watcher.take_due() == frozenset()  # no exception
    assert first.stopped is True

    root.mkdir()
    clock.now = 122.0
    watcher.take_due()
    assert len(factory.created) == 2
    assert factory.created[1].started is True


def test_stop_stops_every_attached_observer(tmp_path: Path) -> None:
    factory = FakeFactory()
    first, second = tmp_path / "one", tmp_path / "two"
    first.mkdir()
    second.mkdir()
    watcher = FolderWatcher([first, second], observer_factory=factory, clock=FakeClock())
    watcher.start()

    watcher.stop()

    assert len(factory.created) == 2
    assert all(observer.stopped for observer in factory.created)


def test_watch_folders_setting_round_trips_and_switches_the_watcher_off(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    assert Settings().watch_folders is True
    write_settings(Settings(watch_folders=False), target)
    assert load_settings(target).watch_folders is False

    roots = (tmp_path / "source",)
    assert build_watcher(Settings(watch_folders=False), roots) is None
    assert isinstance(build_watcher(Settings(watch_folders=True), roots), FolderWatcher)


class _FakeIndexing:
    def __init__(self) -> None:
        self.calls: list[tuple[RunKind, tuple[Path, ...]]] = []

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        self.calls.append((kind, tuple(roots or ())))
        return RunSummary(kind=kind, started=_STARTED)


class _FakeOcr:
    def __init__(self) -> None:
        self.runs = 0

    def run(self) -> object:
        self.runs += 1
        return None


class _FakeWatcher:
    """Returns the scripted hits, one list per ``take_due`` call."""

    def __init__(self, hits: list[frozenset[Path]]) -> None:
        self._hits = hits
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def take_due(self) -> frozenset[Path]:
        return self._hits.pop(0) if self._hits else frozenset()


_STARTED = datetime(2026, 1, 1, tzinfo=UTC)


def test_daemon_watch_hit_runs_a_watch_pass_on_the_touched_root_only(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    conn: IndexConnection = open_migrated_index(db)
    touched = tmp_path / "two"
    indexing = _FakeIndexing()
    ocr = _FakeOcr()
    watcher = _FakeWatcher([frozenset({touched})])

    def sleep(_seconds: float) -> None:
        request_stop(conn)  # one idle slice, then the daemon is told to stop

    daemon = IndexerDaemon(
        indexing=indexing,
        ocr_pass=lambda: ocr,
        connect=lambda: open_migrated_index(db),
        roots=(tmp_path / "one", touched),
        sleep=sleep,
        config=DaemonConfig(idle_seconds=3.0),
        first_kind=None,
        watcher=watcher,
    )

    daemon.run()
    conn.close()

    assert indexing.calls == [(RunKind.WATCH, (touched,))]
    assert watcher.started is True
    assert watcher.stopped is True
    assert ocr.runs == 0


@pytest.mark.slow
@pytest.mark.windows
def test_real_folder_create_modify_delete_rename_are_seen_within_five_seconds(
    tmp_path: Path,
) -> None:
    root = tmp_path / "live"
    root.mkdir()
    watcher = FolderWatcher([root], quiet_seconds=0.2)
    watcher.start()
    try:
        _expect_hit(watcher, root, "create", lambda: (root / "note.txt").write_text("one"))
        _expect_hit(watcher, root, "modify", lambda: (root / "note.txt").write_text("two"))
        _expect_hit(watcher, root, "rename", lambda: (root / "note.txt").rename(root / "memo.txt"))
        _expect_hit(watcher, root, "delete", (root / "memo.txt").unlink)
    finally:
        watcher.stop()


def _expect_hit(
    watcher: FolderWatcher, root: Path, label: str, change: Callable[[], object]
) -> None:
    time.sleep(0.6)  # let the previous step's events arrive and be drained first
    watcher.take_due()
    change()
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if root in watcher.take_due():
            return
        time.sleep(0.05)
    pytest.fail(f"{label} was not seen within 5 seconds")
