"""View model of the settings window (M5-T08). No Qt.

The window edits a copy of the ``Settings`` fields. ``apply`` validates them and hands the
candidate to ``SettingsSaver``. Rebuild and delete are delegated to ``IndexMaintenance``. The
limits, the outcome types and the maintenance parts live in their own modules and are re-exported
here, so their old import path still works.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.common.hotkey_text import parse_hotkey
from docsearch.config.settings import Settings, is_clock_time
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.background import Runner, run_now
from docsearch.gui.viewmodels.settings_edits import SettingsEdits
from docsearch.gui.viewmodels.settings_maintenance import (
    ESTIMATE_HOURS_KEY,
    ESTIMATE_MINUTES_KEY,
    ESTIMATE_UNKNOWN_KEY,
    IndexMaintenance,
    MaintenanceControl,
    describe_estimate,
)
from docsearch.gui.viewmodels.settings_outcome import (
    ApplyOutcome,
    RemovalOutcome,
    changed_fields,
    removed_folders,
)
from docsearch.gui.viewmodels.settings_rules import (
    AUTO_PAUSE_CPU_MAX,
    AUTO_PAUSE_CPU_MIN,
    CONFIG_WORKERS_MAX,
    DPI_RANGE,
    ERROR_AUTO_PAUSE_CPU,
    ERROR_DPI,
    ERROR_HOTKEY,
    ERROR_NIGHTLY_TIME,
    ERROR_SAVE,
    ERROR_SCHEDULE,
    ERROR_WORKERS,
    NIGHTLY_FIELDS,
    RESTART_FIELDS,
    WORKERS_MAX,
    WORKERS_MIN,
)
from docsearch.gui.viewmodels.settings_saver import SettingsSaver
from docsearch.gui.viewmodels.source_folders import first_overlap
from docsearch.services.folder_removal import FolderRemovalService
from docsearch.services.maintenance import RebuildEstimate
from docsearch.services.nightly import NightlySchedule

# Re-exported: these names were defined here before the split and stay importable from here.
__all__ = [
    "AUTO_PAUSE_CPU_MAX",
    "AUTO_PAUSE_CPU_MIN",
    "CONFIG_WORKERS_MAX",
    "DPI_RANGE",
    "ERROR_AUTO_PAUSE_CPU",
    "ERROR_DPI",
    "ERROR_HOTKEY",
    "ERROR_NIGHTLY_TIME",
    "ERROR_SAVE",
    "ERROR_SCHEDULE",
    "ERROR_WORKERS",
    "ESTIMATE_HOURS_KEY",
    "ESTIMATE_MINUTES_KEY",
    "ESTIMATE_UNKNOWN_KEY",
    "NIGHTLY_FIELDS",
    "RESTART_FIELDS",
    "WORKERS_MAX",
    "WORKERS_MIN",
    "ApplyOutcome",
    "MaintenanceControl",
    "SettingsViewModel",
    "changed_fields",
    "describe_estimate",
]


def _ignore(_result: RemovalOutcome) -> None:
    """Result nothing waits for."""


class SettingsViewModel(SettingsEdits):
    """The editable copy of the settings, validation and apply, and the index actions."""

    def __init__(
        self,
        *,
        base: Settings,
        save: Callable[[Settings], None],
        indexer: IndexerControl,
        maintenance: MaintenanceControl,
        catalog: Catalog,
        runner: Runner = run_now,
        schedule: NightlySchedule | None = None,
        on_hotkey_changed: Callable[[str], None] | None = None,
        on_theme_changed: Callable[[str], None] | None = None,
        removal: FolderRemovalService | None = None,
        load: Callable[[], Settings] | None = None,
    ) -> None:
        super().__init__(base)
        self._saver = SettingsSaver(
            save=save,
            indexer=indexer,
            catalog=catalog,
            runner=runner,
            schedule=schedule,
            on_hotkey_changed=on_hotkey_changed,
            on_theme_changed=on_theme_changed,
            removal=removal,
            load=load,
        )
        self._maintenance_actions = IndexMaintenance(
            indexer=indexer,
            maintenance=maintenance,
            runner=runner,
            known_roots=self._known_roots,
        )

    # --- validation and apply ------------------------------------------------------------
    def validate(self) -> tuple[str, ...]:
        """Catalog keys of every problem with the edited values; empty when all is valid."""
        problems: list[str] = []
        if not DPI_RANGE[0] <= self._dpi <= DPI_RANGE[1]:
            problems.append(ERROR_DPI)
        if not WORKERS_MIN <= self._workers <= WORKERS_MAX:
            problems.append(ERROR_WORKERS)
        overlap = first_overlap(self._folders.folders)
        if overlap is not None:
            problems.append(overlap)
        if not is_clock_time(self._nightly_time):
            problems.append(ERROR_NIGHTLY_TIME)
        if not AUTO_PAUSE_CPU_MIN <= self._auto_pause_cpu <= AUTO_PAUSE_CPU_MAX:
            problems.append(ERROR_AUTO_PAUSE_CPU)
        if self._hotkey and parse_hotkey(self._hotkey) is None:
            problems.append(ERROR_HOTKEY)
        return tuple(problems)

    def removed_roots(self) -> tuple[Path, ...]:
        """The saved folders the edited list no longer has: a Save removes them (M14-T24)."""
        return removed_folders(self._base.roots, self.roots)

    def apply(self, on_removed: Callable[[RemovalOutcome], None] = _ignore) -> ApplyOutcome:
        """Validate, then save through ``SettingsSaver`` (nightly task, file, language, restart).

        ``on_removed`` gets the result of a folder removal, when the save makes one (M14-T24).
        """
        problems = self.validate()
        if problems:
            return ApplyOutcome(error=problems[0])
        return self._saver.apply(self._base, self._candidate(), self._store, on_removed)

    # --- rebuild and delete (delegated) -----------------------------------------------
    def request_estimate(self, on_ready: Callable[[RebuildEstimate | None], None]) -> None:
        """Estimate the rebuild in the background; ``None`` is passed when it cannot be read."""
        self._maintenance_actions.request_estimate(on_ready)

    def start_rebuild(self, done: Callable[[bool], None]) -> None:
        """Stop the indexer, rebuild the index, start the indexer again; ``done(ok)`` after."""
        self._maintenance_actions.start_rebuild(done)

    def start_delete(self, done: Callable[[bool], None]) -> None:
        """Stop the indexer and delete the index; the indexer stays stopped. ``done(ok)`` after."""
        self._maintenance_actions.start_delete(done)
