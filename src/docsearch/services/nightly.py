"""The nightly check (M6-T03): the headless pass the scheduled task runs, and the schedule sync.

``run_nightly_pass`` is what ``docsearch index --scheduled`` calls. When the desktop app's indexer
is running, it does nothing (only one writer at a time) and returns ``None``. Otherwise it runs
one pass recorded as ``RunKind.NIGHTLY``. The OCR pass follows the indexing pass, because the
container's indexing service has the OCR pass wired. Failed files are recorded by the pass and do
not fail the run.

``sync_schedule`` registers or removes the task so that it matches the saved settings. The
settings window calls it through this module, never through a widget.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from docsearch.domain.enums import RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.db import IndexConnection
from docsearch.services.container import Container
from docsearch.services.daemon import DaemonState, daemon_state
from docsearch.services.indexing import open_default_index


class NightlySchedule(Protocol):
    """The part of ``TaskScheduler`` the settings use."""

    def register(self, at: str) -> None:
        """Create the daily task at ``at`` (HH:MM)."""
        ...

    def unregister(self) -> None:
        """Remove the daily task."""
        ...


def sync_schedule(schedule: NightlySchedule, enabled: bool, at: str) -> None:
    """Make the scheduled task match the settings: registered at ``at``, or removed."""
    if enabled:
        schedule.register(at)
    else:
        schedule.unregister()


def indexer_is_running(connect: Callable[[], IndexConnection] = open_default_index) -> bool:
    """True when the desktop app's indexer is running (its heartbeat is fresh)."""
    conn = connect()
    try:
        return daemon_state(conn) is not DaemonState.STOPPED
    finally:
        conn.close()


def run_nightly_pass(
    container: Container,
    roots: Sequence[Path],
    *,
    running: Callable[[], bool] = indexer_is_running,
) -> RunSummary | None:
    """One nightly pass over ``roots``; ``None`` when the indexer is already running.

    Errors from the indexing service (the index or the configuration) propagate as
    ``DocSearchError``; the caller maps them to an exit code.
    """
    if running():
        return None
    return container.indexing.run(RunKind.NIGHTLY, roots=roots)
