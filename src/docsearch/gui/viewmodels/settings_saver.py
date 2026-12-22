"""Writes validated settings: nightly task, config file, language, shortcut and indexer restart.

The order of the steps is the order the settings window always used: the nightly task first (a
failure keeps the window open and saves nothing), then the config file, then the side effects.
No Qt.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.settings_outcome import (
    ApplyOutcome,
    RemovalOutcome,
    changed_fields,
    removed_folders,
)
from docsearch.gui.viewmodels.settings_rules import (
    ERROR_SAVE,
    ERROR_SCHEDULE,
    NIGHTLY_FIELDS,
    RESTART_FIELDS,
)
from docsearch.platform.scheduler import ScheduleError
from docsearch.services.folder_removal import FolderRemovalService, RemovalReport
from docsearch.services.nightly import NightlySchedule, sync_schedule

_LOG = logging.getLogger("docsearch.settings")


def _ignore(_result: object) -> None:
    """Default delivery for work whose result nobody shows."""


class SettingsSaver:
    """Saves a validated candidate and applies what changed. The callers validate first."""

    def __init__(
        self,
        *,
        save: Callable[[Settings], None],
        indexer: IndexerControl,
        catalog: Catalog,
        runner: Runner,
        schedule: NightlySchedule | None,
        on_hotkey_changed: Callable[[str], None] | None,
        on_theme_changed: Callable[[str], None] | None = None,
        removal: FolderRemovalService | None = None,
        load: Callable[[], Settings] | None = None,
    ) -> None:
        self._save = save
        self._removal = removal
        self._load = load
        self._indexer = indexer
        self._catalog = catalog
        self._runner = runner
        self._schedule = schedule
        self._on_hotkey_changed = on_hotkey_changed
        self._on_theme_changed = on_theme_changed

    def apply(
        self,
        base: Settings,
        new: Settings,
        store: Callable[[Settings], None],
        on_removed: Callable[[RemovalOutcome], None] = _ignore,
    ) -> ApplyOutcome:
        """Save ``new`` when it differs from ``base``; ``store`` gets it right after the save.

        A folder that ``new`` no longer watches is removed from the index on the runner, which
        also restarts the indexer; ``on_removed`` gets the result then (M14-T24).
        """
        changed = changed_fields(base, new)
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
        store(new)
        if new.ui_language != self._catalog.language:
            self._catalog.set_language(new.ui_language)
        if self._on_hotkey_changed is not None and "hotkey" in changed:
            self._on_hotkey_changed(new.hotkey)
        if self._on_theme_changed is not None and "theme" in changed:
            self._on_theme_changed(new.theme)
        removed = removed_folders(base.roots, new.roots)
        removal = self._removal
        if removed and removal is not None:
            self._runner(lambda: self._remove_then_restart(removal, removed, new.roots), on_removed)
            return ApplyOutcome(changed=changed, restarted=True, removed=removed)
        restart = bool(RESTART_FIELDS.intersection(changed))
        if restart:
            self._runner(self._restart_indexer, _ignore)
        return ApplyOutcome(changed=changed, restarted=restart)

    def _remove_then_restart(
        self, removal: FolderRemovalService, folders: tuple[Path, ...], kept: tuple[Path, ...]
    ) -> RemovalOutcome:
        """Runs on the runner: mark, stop the indexer, remove, and always start it again."""
        try:
            unmarked = () if _marked(removal, folders) else folders
            with removal.turn():
                report = self._stop_and_finish(removal, unmarked, kept)
            return RemovalOutcome(folders=report.folders, files=report.files)
        except Exception as exc:  # boundary: the rest is done at the next update; the app goes on
            _LOG.error(
                "folder removal not finished (%s); it resumes at the next update",
                type(exc).__name__,
            )
            return RemovalOutcome(folders=folders, failed=True)

    def _stop_and_finish(
        self,
        removal: FolderRemovalService,
        unmarked: tuple[Path, ...],
        kept: tuple[Path, ...],
    ) -> RemovalReport:
        """Remove while the indexer is stopped. The caller holds the turn.

        ``unmarked`` are folders the busy index did not take before; they are marked here.

        The folders kept are read from the config now: another removal may have been saved while
        this one waited, and its folder must not count as added again.
        """
        try:
            self._indexer.stop()
            removal.request(unmarked)
            return removal.finish(kept if self._load is None else self._load().roots)
        finally:
            self._indexer.start()

    def _sync_schedule(self, new: Settings, changed: tuple[str, ...]) -> None:
        """Register or remove the nightly task when its settings changed (no schedule: nothing)."""
        if self._schedule is None or NIGHTLY_FIELDS.isdisjoint(changed):
            return
        sync_schedule(self._schedule, new.nightly_enabled, new.nightly_time)

    def _restart_indexer(self) -> None:
        """Runs on the runner; waits for a folder removal, which needs the indexer stopped."""
        with nullcontext() if self._removal is None else self._removal.turn():
            self._indexer.stop()
            self._indexer.start()


def _marked(removal: FolderRemovalService, folders: tuple[Path, ...]) -> bool:
    """Mark ``folders`` at once, so a closed app still removes them; False when it failed."""
    try:
        removal.request(folders)
    except Exception as exc:  # tried again once the indexer is stopped
        _LOG.warning("folder removal not marked yet (%s)", type(exc).__name__)
        return False
    return True
