"""Folder watcher: a file change under a source root asks for a targeted check (M6-T02).

Events are only a hint. Every event, whatever its type, marks its root as touched in a
``Debouncer``. When the root has been quiet for ``quiet_seconds`` the daemon runs
``RunKind.WATCH`` on it, and that run re-reads the real state, so a missed or duplicate event
never corrupts the index.

Watchdog calls back on its own thread. The handler only touches the debouncer, which is
guarded by a lock. The observers themselves are started, stopped and re-attached on the
daemon thread (``take_due`` and ``start``). Nothing here touches the database.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from docsearch.common.fs import to_os_path

log = logging.getLogger(__name__)

REATTACH_SECONDS = 60.0
UNAVAILABLE_REASON = "root_offline"


class Debouncer:
    """Remembers when each root was last touched. Thread-safe; the clock is injected."""

    def __init__(
        self, quiet_seconds: float = 3.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._quiet = quiet_seconds
        self._clock = clock
        self._last: dict[Path, float] = {}
        self._lock = threading.Lock()

    def touch(self, root: Path) -> None:
        """Record a change under ``root`` now."""
        with self._lock:
            self._last[root] = self._clock()

    def due(self) -> frozenset[Path]:
        """Roots quiet for at least ``quiet_seconds``. They are removed from the debouncer."""
        now = self._clock()
        with self._lock:
            ready = frozenset(
                root for root, last in self._last.items() if now - last >= self._quiet
            )
            for root in ready:
                del self._last[root]
        return ready


class WatchObserver(Protocol):
    """The part of a watchdog observer the watcher uses (a fake in tests)."""

    def schedule(self, handler: FileSystemEventHandler, path: str, *, recursive: bool) -> object:
        """Watch ``path`` (recursively when asked) and send its events to ``handler``."""
        ...

    def start(self) -> None:
        """Start the observer thread."""
        ...

    def stop(self) -> None:
        """Ask the observer thread to end."""
        ...

    def join(self) -> None:
        """Wait for the observer thread to end."""
        ...


def _new_observer() -> WatchObserver:
    return Observer()


class _RootHandler(FileSystemEventHandler):
    """Turns every event under one root into a touch. The event type is ignored on purpose."""

    def __init__(self, root: Path, touch: Callable[[Path], None]) -> None:
        super().__init__()
        self._root = root
        self._touch = touch

    def on_any_event(self, event: FileSystemEvent) -> None:
        self._touch(self._root)


def _is_folder(root: Path) -> bool:
    return Path(to_os_path(root)).is_dir()


class FolderWatcher:
    """One recursive observer per root. A root that is offline is skipped and retried later.

    ``start`` attaches what is available now. ``take_due`` (called by the daemon every slice)
    retries the attach at most every ``REATTACH_SECONDS`` and returns the roots due for a check.
    """

    def __init__(
        self,
        roots: Sequence[Path],
        *,
        quiet_seconds: float = 3.0,
        observer_factory: Callable[[], WatchObserver] = _new_observer,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._roots = tuple(roots)
        self._factory = observer_factory
        self._clock = clock
        self._debouncer = Debouncer(quiet_seconds, clock)
        self._observers: dict[Path, WatchObserver] = {}
        self._unavailable: set[Path] = set()
        self._next_attempt = 0.0

    def start(self) -> None:
        """Attach every root that is available now; the others are retried by ``take_due``."""
        self._maintain()

    def stop(self) -> None:
        """Stop and wait for every observer that is attached."""
        observers = list(self._observers.values())
        self._observers.clear()
        for observer in observers:
            observer.stop()
        for observer in observers:
            observer.join()

    def take_due(self) -> frozenset[Path]:
        """Roots with a quiet change burst. Also retries offline roots every 60 seconds."""
        self._maintain()
        return self._debouncer.due()

    def _maintain(self) -> None:
        now = self._clock()
        if now < self._next_attempt:
            return
        self._next_attempt = now + REATTACH_SECONDS
        for root in self._roots:
            self._sync_root(root)

    def _sync_root(self, root: Path) -> None:
        available = _is_folder(root)
        attached = root in self._observers
        if attached and not available:
            self._detach(root)
        elif available and not attached:
            self._attach(root)
        elif not available:
            self._report_unavailable(root)

    def _attach(self, root: Path) -> None:
        observer = self._factory()
        try:
            observer.schedule(
                _RootHandler(root, self._debouncer.touch), to_os_path(root), recursive=True
            )
            observer.start()
        except OSError:
            self._report_unavailable(root)
            return
        self._observers[root] = observer
        self._unavailable.discard(root)

    def _detach(self, root: Path) -> None:
        observer = self._observers.pop(root)
        observer.stop()
        observer.join()
        self._report_unavailable(root)

    def _report_unavailable(self, root: Path) -> None:
        """Log once per outage, not on every retry."""
        if root not in self._unavailable:
            self._unavailable.add(root)
            log.warning("root unavailable: %s (%s)", root, UNAVAILABLE_REASON)
