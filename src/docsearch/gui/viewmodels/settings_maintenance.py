"""Index rebuild, delete and rebuild estimate of the settings window (M5-T08). No Qt.

Every action stops the indexer first and runs through the ``Runner``, so the UI thread never waits
for the indexer or the database.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.background import Runner, guarded
from docsearch.services.maintenance import DeleteReport, RebuildEstimate

ESTIMATE_UNKNOWN_KEY = "rebuild.unknown"
ESTIMATE_HOURS_KEY = "rebuild.estimate_hours"
ESTIMATE_MINUTES_KEY = "rebuild.estimate_minutes"

__all__ = [
    "ESTIMATE_HOURS_KEY",
    "ESTIMATE_MINUTES_KEY",
    "ESTIMATE_UNKNOWN_KEY",
    "IndexMaintenance",
    "MaintenanceControl",
    "describe_estimate",
]


class MaintenanceControl(Protocol):
    """The part of ``MaintenanceService`` the settings use."""

    def estimate_rebuild(self, roots: tuple[Path, ...]) -> RebuildEstimate:
        """Estimate the rebuild time."""
        ...

    def rebuild_index(self, roots: tuple[Path, ...]) -> None:
        """Rebuild the index."""
        ...

    def delete_index(self, roots: tuple[Path, ...]) -> DeleteReport:
        """Delete the index and report what was removed (counts only)."""
        ...


def describe_estimate(estimate: RebuildEstimate | None, catalog: Catalog) -> str:
    """The estimate in plain words, from the catalog; the unknown wording when there is none."""
    if estimate is None or estimate.hours is None:
        return catalog.t(ESTIMATE_UNKNOWN_KEY)
    if estimate.hours < 1:
        return catalog.t(ESTIMATE_MINUTES_KEY, minutes=max(1, round(estimate.hours * 60)))
    return catalog.t(ESTIMATE_HOURS_KEY, hours=round(estimate.hours))


class IndexMaintenance:
    """Estimate, rebuild and delete the index for the folders the caller names."""

    def __init__(
        self,
        *,
        indexer: IndexerControl,
        maintenance: MaintenanceControl,
        runner: Runner,
        known_roots: Callable[[], tuple[Path, ...]],
    ) -> None:
        self._indexer = indexer
        self._maintenance = maintenance
        self._runner = runner
        self._known_roots = known_roots

    def request_estimate(self, on_ready: Callable[[RebuildEstimate | None], None]) -> None:
        """Estimate the rebuild in the background; ``None`` is passed when it cannot be read."""
        roots = self._known_roots()
        self._runner(lambda: guarded(lambda: self._maintenance.estimate_rebuild(roots)), on_ready)

    def start_rebuild(self, done: Callable[[bool], None]) -> None:
        """Stop the indexer, rebuild the index, start the indexer again; ``done(ok)`` after."""
        roots = self._known_roots()
        self._runner(lambda: guarded(lambda: self._rebuild_steps(roots)) is True, done)

    def _rebuild_steps(self, roots: tuple[Path, ...]) -> bool:
        self._indexer.stop()
        try:
            self._maintenance.rebuild_index(roots)
        finally:
            self._indexer.start()
        return True

    def start_delete(self, done: Callable[[bool], None]) -> None:
        """Stop the indexer and delete the index; the indexer stays stopped. ``done(ok)`` after."""
        roots = self._known_roots()
        self._runner(lambda: guarded(lambda: self._delete_steps(roots)) is True, done)

    def _delete_steps(self, roots: tuple[Path, ...]) -> bool:
        self._indexer.stop()
        self._maintenance.delete_index(roots)
        return True
