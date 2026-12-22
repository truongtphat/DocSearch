"""Writes validated settings: nightly task, config file, language, shortcut and indexer restart.

The order of the steps is the order the settings window always used: the nightly task first (a
failure keeps the window open and saves nothing), then the config file, then the side effects.
No Qt.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.background import Runner
from docsearch.gui.viewmodels.settings_outcome import ApplyOutcome, changed_fields
from docsearch.gui.viewmodels.settings_rules import (
    ERROR_SAVE,
    ERROR_SCHEDULE,
    NIGHTLY_FIELDS,
    RESTART_FIELDS,
)
from docsearch.platform.scheduler import ScheduleError
from docsearch.services.nightly import NightlySchedule, sync_schedule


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
    ) -> None:
        self._save = save
        self._indexer = indexer
        self._catalog = catalog
        self._runner = runner
        self._schedule = schedule
        self._on_hotkey_changed = on_hotkey_changed
        self._on_theme_changed = on_theme_changed

    def apply(
        self, base: Settings, new: Settings, store: Callable[[Settings], None]
    ) -> ApplyOutcome:
        """Save ``new`` when it differs from ``base``; ``store`` gets it right after the save."""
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
        restart = bool(RESTART_FIELDS.intersection(changed))
        if restart:
            self._runner(self._restart_indexer, _ignore)
        return ApplyOutcome(changed=changed, restarted=restart)

    def _sync_schedule(self, new: Settings, changed: tuple[str, ...]) -> None:
        """Register or remove the nightly task when its settings changed (no schedule: nothing)."""
        if self._schedule is None or NIGHTLY_FIELDS.isdisjoint(changed):
            return
        sync_schedule(self._schedule, new.nightly_enabled, new.nightly_time)

    def _restart_indexer(self) -> None:
        self._indexer.stop()
        self._indexer.start()
