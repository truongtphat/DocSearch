"""The "Extract archives" dialog's view model (M9-T10). No Qt.

``start_plan`` plans the archives under the configured folders, ``extract`` runs the plan, and
both run through the runner (a worker thread in the app), so the window never waits for them.
Progress reports come from the worker thread: they are stored under a lock and read by the
dialog's timer; only stage changes are announced to observers, on the thread of the runner's
``done`` callback. Only class names of errors are kept, never messages or paths.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
)
from docsearch.gui.viewmodels.background import Runner

_LOG = logging.getLogger(__name__)


class ArchivesStage(StrEnum):
    """What the dialog shows: one page per stage."""

    PLANNING = "planning"
    READY = "ready"
    NOTHING = "nothing"
    EXTRACTING = "extracting"
    DONE = "done"
    ERROR = "error"


class ArchivePlanner(Protocol):
    """The part of ``ArchiveService`` the dialog uses."""

    def plan(self, roots: Sequence[Path] | None = None) -> ArchivePlan:
        """What a run would do under ``roots``. Writes nothing."""
        ...

    def extract(
        self,
        plan: ArchivePlan,
        *,
        progress: Callable[[ArchiveProgress], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> ArchiveRunSummary:
        """Extract the archives of ``plan``."""
        ...


def _attempt[T](work: Callable[[], T]) -> tuple[T | None, str | None]:
    """Run ``work``. A ``DocSearchError`` gives ``(None, class name)``; the message is dropped."""
    try:
        return work(), None
    except DocSearchError as exc:
        name = type(exc).__name__
        _LOG.warning("archive work failed: %s", name)
        return None, name


class ArchivesViewModel:
    """Plans, extracts and cancels; tells the dialog when the stage changes."""

    def __init__(
        self,
        service: ArchivePlanner,
        runner: Runner,
        roots: Callable[[], Sequence[Path]],
        update_now: Callable[[], None],
    ) -> None:
        self._service = service
        self._runner = runner
        self._roots = roots
        self._update_now = update_now
        self._stage = ArchivesStage.PLANNING
        self._plan: ArchivePlan | None = None
        self._summary: ArchiveRunSummary | None = None
        self._error: str | None = None
        self._cancel = threading.Event()
        self._progress_lock = threading.Lock()
        self._progress: ArchiveProgress | None = None
        self._changed: Observable[None] = Observable()

    @property
    def stage(self) -> ArchivesStage:
        """The stage the dialog shows."""
        return self._stage

    @property
    def plan(self) -> ArchivePlan | None:
        """The plan of the last planning run, or ``None``."""
        return self._plan

    @property
    def summary(self) -> ArchiveRunSummary | None:
        """The summary of the last extraction, or ``None``."""
        return self._summary

    @property
    def progress(self) -> ArchiveProgress | None:
        """The latest progress report of the running extraction (read from any thread)."""
        with self._progress_lock:
            return self._progress

    @property
    def error(self) -> str | None:
        """The class name of the error that ended the last run; never a message."""
        return self._error

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after the stage changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def start_plan(self) -> None:
        """Plan the archives of the configured folders in the background."""
        self._error = None
        self._summary = None
        self._set_stage(ArchivesStage.PLANNING)
        self._runner(lambda: _attempt(lambda: self._service.plan(self._roots())), self._after_plan)

    def extract(self) -> None:
        """Extract the planned archives in the background; only from the READY stage."""
        plan = self._plan
        if self._stage is not ArchivesStage.READY or plan is None:
            return
        self._cancel.clear()
        self._error = None
        with self._progress_lock:
            self._progress = None
        self._set_stage(ArchivesStage.EXTRACTING)
        self._runner(
            lambda: _attempt(
                lambda: self._service.extract(
                    plan, progress=self._on_progress, cancel=self._cancel.is_set
                )
            ),
            self._after_extract,
        )

    def cancel(self) -> None:
        """Ask the running extraction to stop before its next archive."""
        self._cancel.set()

    def check_now(self) -> None:
        """Start an index pass now, so the new files become searchable."""
        self._update_now()

    def _on_progress(self, event: ArchiveProgress) -> None:
        """Called on the worker thread for each archive."""
        with self._progress_lock:
            self._progress = event

    def _after_plan(self, outcome: tuple[ArchivePlan | None, str | None]) -> None:
        plan, error = outcome
        if plan is None:
            self._fail(error)
            return
        self._plan = plan
        if plan.to_extract == 0:
            self._set_stage(ArchivesStage.NOTHING)
        else:
            self._set_stage(ArchivesStage.READY)

    def _after_extract(self, outcome: tuple[ArchiveRunSummary | None, str | None]) -> None:
        summary, error = outcome
        if summary is None:
            self._fail(error)
            return
        self._summary = summary
        self._set_stage(ArchivesStage.DONE)

    def _fail(self, error: str | None) -> None:
        self._error = error
        self._set_stage(ArchivesStage.ERROR)

    def _set_stage(self, stage: ArchivesStage) -> None:
        self._stage = stage
        self._changed.notify(None)
