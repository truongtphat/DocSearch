"""View model of the settings window and of the index rebuild and delete (M5-T08). No Qt.

The window edits a copy of the ``Settings`` fields. ``apply`` validates them, writes the changed
ones through the config layer (the ``save`` callable), changes the UI language when asked and
restarts the indexer when a setting it reads has changed. Rebuild and delete stop the indexer
first; both run through the ``Runner`` so the UI thread never waits for the indexer.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import ConfigError
from docsearch.common.hotkey_text import parse_hotkey
from docsearch.config.settings import Settings, is_clock_time
from docsearch.domain.enums import OcrMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.source_folders import SourceFolders, first_overlap
from docsearch.platform.scheduler import ScheduleError
from docsearch.services.maintenance import DeleteReport, RebuildEstimate
from docsearch.services.nightly import NightlySchedule, sync_schedule

DPI_RANGE: tuple[int, int] = (150, 400)
WORKERS_MIN = 1
# The config layer accepts up to 32 workers; this window never offers more than the machine has.
CONFIG_WORKERS_MAX = 32
WORKERS_MAX = max(WORKERS_MIN, min(os.cpu_count() or WORKERS_MIN, CONFIG_WORKERS_MAX))
# Settings the indexer process reads when it starts. Changing one restarts the indexer.
RESTART_FIELDS: frozenset[str] = frozenset(
    {"roots", "excluded_folders", "ocr_mode", "ocr_dpi", "workers"}
)
ERROR_DPI = "settings.error.dpi"
ERROR_WORKERS = "settings.error.workers"
ERROR_SAVE = "settings.error.save"
ERROR_NIGHTLY_TIME = "settings.error.nightly_time"
ERROR_AUTO_PAUSE_CPU = "settings.error.auto_pause_cpu"
AUTO_PAUSE_CPU_MIN = 10
AUTO_PAUSE_CPU_MAX = 100
ERROR_SCHEDULE = "settings.error.schedule"
ERROR_HOTKEY = "settings.hotkey_invalid"
# Settings that decide whether and when the nightly task runs (M6-T03).
NIGHTLY_FIELDS: frozenset[str] = frozenset({"nightly_enabled", "nightly_time"})
ESTIMATE_UNKNOWN_KEY = "rebuild.unknown"
ESTIMATE_HOURS_KEY = "rebuild.estimate_hours"
ESTIMATE_MINUTES_KEY = "rebuild.estimate_minutes"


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


@dataclass(frozen=True, slots=True)
class ApplyOutcome:
    """What ``apply`` did. ``error`` is a catalog key; ``None`` when nothing failed."""

    changed: tuple[str, ...] = ()
    restarted: bool = False
    error: str | None = None


def changed_fields(old: Settings, new: Settings) -> tuple[str, ...]:
    """Names of the ``Settings`` fields whose values differ, in declaration order."""
    return tuple(
        field.name
        for field in fields(Settings)
        if getattr(old, field.name) != getattr(new, field.name)
    )


def describe_estimate(estimate: RebuildEstimate | None, catalog: Catalog) -> str:
    """The estimate in plain words, from the catalog; the unknown wording when there is none."""
    if estimate is None or estimate.hours is None:
        return catalog.t(ESTIMATE_UNKNOWN_KEY)
    if estimate.hours < 1:
        return catalog.t(ESTIMATE_MINUTES_KEY, minutes=max(1, round(estimate.hours * 60)))
    return catalog.t(ESTIMATE_HOURS_KEY, hours=round(estimate.hours))


def _ignore(_result: object) -> None:
    """Default delivery for work whose result nobody shows."""


class SettingsViewModel:
    """The editable copy of the settings and the actions of the Advanced page."""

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
    ) -> None:
        self._base = base
        self._save = save
        self._indexer = indexer
        self._maintenance = maintenance
        self._catalog = catalog
        self._runner = runner
        self._schedule = schedule
        self._on_hotkey_changed = on_hotkey_changed
        self._hotkey = base.hotkey
        self._folders = SourceFolders(base.roots)
        self._excluded: list[str] = list(base.excluded_folders)
        self._ocr_mode = OcrMode(base.ocr_mode)
        self._dpi = base.ocr_dpi
        self._workers = base.workers
        self._language = base.ui_language
        self._notifications = base.notifications
        self._startup_check = base.startup_check
        self._watch_folders = base.watch_folders
        self._nightly_enabled = base.nightly_enabled
        self._nightly_time = base.nightly_time
        self._auto_pause = base.auto_pause
        self._auto_pause_cpu = base.auto_pause_cpu_percent

    # --- the editable values ---------------------------------------------------------------
    @property
    def roots(self) -> tuple[Path, ...]:
        """The folders to search, as edited."""
        return self._folders.folders

    @property
    def excluded_folders(self) -> tuple[str, ...]:
        """Folder names the indexer skips, as edited."""
        return tuple(self._excluded)

    @property
    def ocr_mode(self) -> OcrMode:
        """The scanned-page mode, as edited."""
        return self._ocr_mode

    @property
    def dpi(self) -> int:
        """The scan reading resolution, as edited."""
        return self._dpi

    @property
    def workers(self) -> int:
        """Files read at the same time, as edited."""
        return self._workers

    @property
    def ui_language(self) -> str:
        """The language code chosen for the window texts."""
        return self._language

    @property
    def notifications(self) -> bool:
        """Whether desktop notifications are wanted."""
        return self._notifications

    @property
    def hotkey(self) -> str:
        """The global shortcut as typed or chosen; empty means none (M14-T12)."""
        return self._hotkey

    def set_hotkey(self, text: str) -> None:
        """Set the shortcut text; ``validate`` reports text that is not a usable shortcut."""
        self._hotkey = text.strip()

    @property
    def startup_check(self) -> bool:
        """Whether the indexer checks for new and changed files when it starts (M6-T01)."""
        return self._startup_check

    @property
    def watch_folders(self) -> bool:
        """Whether the indexer watches the folders for changes (M6-T02)."""
        return self._watch_folders

    @property
    def nightly_enabled(self) -> bool:
        """Whether the nightly check runs (M6-T03); registered when the settings are applied."""
        return self._nightly_enabled

    @property
    def nightly_time(self) -> str:
        """The time of the nightly check as typed, ``HH:MM``."""
        return self._nightly_time

    @property
    def auto_pause(self) -> bool:
        """Whether the OCR workers pause on battery or a busy CPU (M6-T04)."""
        return self._auto_pause

    @property
    def auto_pause_cpu(self) -> int:
        """The CPU share (percent) above which the workers pause, as edited."""
        return self._auto_pause_cpu

    def set_auto_pause(self, enabled: bool) -> None:
        """Turn auto-pause on or off; it applies the next time the indexer starts."""
        self._auto_pause = enabled

    def set_auto_pause_cpu(self, value: int) -> None:
        """Set the CPU limit; ``validate`` checks the range."""
        self._auto_pause_cpu = value

    def set_nightly_enabled(self, enabled: bool) -> None:
        """Turn the nightly check on or off (applied by ``apply``)."""
        self._nightly_enabled = enabled

    def set_nightly_time(self, text: str) -> None:
        """Set the nightly time as typed; ``validate`` checks the format."""
        self._nightly_time = text.strip()

    def set_ocr_mode(self, mode: OcrMode) -> None:
        """Choose the scanned-page mode."""
        self._ocr_mode = OcrMode(mode)

    def set_dpi(self, value: int) -> None:
        """Set the reading resolution; ``validate`` reports values out of range."""
        self._dpi = value

    def set_workers(self, value: int) -> None:
        """Set the number of files read at the same time; ``validate`` checks the range."""
        self._workers = value

    def set_ui_language(self, code: str) -> None:
        """Choose the language of the window texts (applied by ``apply``)."""
        self._language = code

    def set_notifications(self, enabled: bool) -> None:
        """Turn desktop notifications on or off (read by the notifier, M5-T09)."""
        self._notifications = enabled

    def set_startup_check(self, enabled: bool) -> None:
        """Turn the start-up check on or off; it applies the next time the indexer starts."""
        self._startup_check = enabled

    def set_watch_folders(self, enabled: bool) -> None:
        """Turn the folder watcher on or off; it applies the next time the indexer starts."""
        self._watch_folders = enabled

    def add_root(self, path: Path) -> str | None:
        """Add a folder to search; returns the catalog key of a refusal, or ``None``."""
        return self._folders.add(path)

    def remove_root(self, path: Path) -> None:
        """Remove a folder from the list to search."""
        self._folders.remove(path)

    def add_excluded(self, name: str) -> bool:
        """Add a folder name to skip; False when the name is empty or already listed."""
        clean = name.strip()
        if not clean or clean in self._excluded:
            return False
        self._excluded.append(clean)
        return True

    def remove_excluded(self, name: str) -> None:
        """Remove a folder name from the skip list."""
        self._excluded = [item for item in self._excluded if item != name]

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

    def apply(self) -> ApplyOutcome:
        """Validate, update the nightly task, write the changed settings, apply the language and
        restart the indexer if needed.

        The task is changed first: when that fails, nothing is saved and the window stays open.
        """
        problems = self.validate()
        if problems:
            return ApplyOutcome(error=problems[0])
        new = self._candidate()
        changed = changed_fields(self._base, new)
        if not changed:
            return ApplyOutcome()
        try:
            self._sync_schedule(new, changed)
        except ScheduleError:
            return ApplyOutcome(error=ERROR_SCHEDULE)
        try:
            self._save(new)
        except ConfigError:
            return ApplyOutcome(error=ERROR_SAVE)
        self._base = new
        if new.ui_language != self._catalog.language:
            self._catalog.set_language(new.ui_language)
        if self._on_hotkey_changed is not None and "hotkey" in changed:
            self._on_hotkey_changed(new.hotkey)
        restart = bool(RESTART_FIELDS.intersection(changed))
        if restart:
            self._runner(self._restart_indexer, _ignore)
        return ApplyOutcome(changed=changed, restarted=restart)

    def _candidate(self) -> Settings:
        return replace(
            self._base,
            roots=self._folders.folders,
            excluded_folders=tuple(self._excluded),
            ocr_mode=self._ocr_mode,
            ocr_dpi=self._dpi,
            workers=self._workers,
            ui_language=self._language,
            notifications=self._notifications,
            startup_check=self._startup_check,
            watch_folders=self._watch_folders,
            nightly_enabled=self._nightly_enabled,
            nightly_time=self._nightly_time,
            auto_pause=self._auto_pause,
            auto_pause_cpu_percent=self._auto_pause_cpu,
            hotkey=self._hotkey,
        )

    def _sync_schedule(self, new: Settings, changed: tuple[str, ...]) -> None:
        """Register or remove the nightly task when its settings changed (no schedule: nothing)."""
        if self._schedule is None or NIGHTLY_FIELDS.isdisjoint(changed):
            return
        sync_schedule(self._schedule, new.nightly_enabled, new.nightly_time)

    def _restart_indexer(self) -> None:
        self._indexer.stop()
        self._indexer.start()

    # --- rebuild and delete --------------------------------------------------------------
    def _known_roots(self) -> tuple[Path, ...]:
        """Saved and edited folders: the index work must not touch either set."""
        return tuple(dict.fromkeys((*self._base.roots, *self._folders.folders)))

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
