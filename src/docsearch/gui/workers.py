"""Runs view-model work on a ``QThreadPool`` and delivers the result to the UI thread (M5-T03).

``PoolRunner`` is the ``Runner`` the search view model gets in the app. ``work`` runs on a pool
thread; the result is passed to ``done`` through a queued signal, so ``done`` always runs on the
UI thread. The bridge object is created on the UI thread and deleted after its delivery. An
exception raised by ``work`` is not caught here; Qt reports it and the view model stays busy.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class _Bridge(QObject):
    """Carries one result from a pool thread to the UI thread."""

    delivered = Signal(object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._job: QRunnable | None = None  # kept alive until the result is delivered
        self.delivered.connect(self._deliver)

    def keep(self, job: QRunnable) -> None:
        """Hold ``job`` until its result has been delivered."""
        self._job = job

    @Slot(object)
    def _deliver(self, payload: object) -> None:
        pair = cast(tuple[Callable[[Any], None], Any], payload)
        callback, value = pair
        self._job = None
        try:
            callback(value)
        finally:
            self.deleteLater()


class _Job(QRunnable):
    """Runs ``work`` on a pool thread and sends its result back through the bridge."""

    def __init__(
        self, work: Callable[[], Any], done: Callable[[Any], None], bridge: _Bridge
    ) -> None:
        super().__init__()
        self._work = work
        self._done = done
        self._bridge = bridge

    def run(self) -> None:
        value = self._work()
        self._bridge.delivered.emit((self._done, value))


class PoolRunner(QObject):
    """A ``Runner`` that uses a thread pool. Create it on the UI thread."""

    def __init__(self, pool: QThreadPool | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance() if pool is None else pool

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Run ``work`` on the pool; call ``done`` with its result on the UI thread."""
        bridge = _Bridge(self)
        job = _Job(work, done, bridge)
        bridge.keep(job)
        self._pool.start(job)
