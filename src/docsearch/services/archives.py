"""Archive service: the one API the CLI and the GUI use for archive extraction (M9-T08, D-073).

``plan`` finds the archives under the configured folders and says what a run would do; it
writes nothing. ``extract`` works through a plan (see ``archive_run``) and records each outcome
in ``archive_extractions``. The next index run picks up the extracted documents like any others.
Problems with archives are recorded only there, never in the ``failures`` table.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from docsearch.archives import ArchiveRegistry
from docsearch.common.errors import RootOfflineError
from docsearch.config.settings import Settings
from docsearch.domain.archives import (
    ArchivePlan,
    ArchiveProgress,
    ArchiveRunSummary,
    PlannedArchive,
)
from docsearch.index.archive_repository import ArchiveExtractionRepository
from docsearch.index.db import IndexConnection
from docsearch.scanning.walker import Walker, WalkError
from docsearch.services.archive_plan import (
    ARCHIVE_GLOBS,
    READ_ERRORS,
    plan_item,
    scan_archives,
)
from docsearch.services.archive_run import ExtractRun


class ArchiveService:
    """Plans and runs archive extraction. Collaborators are injected so tests can fake them."""

    def __init__(
        self,
        settings: Settings,
        *,
        registry: ArchiveRegistry,
        connect: Callable[[], IndexConnection],
        clock: Callable[[], datetime],
        disk_usage: Callable[[str], Any] = shutil.disk_usage,
    ) -> None:
        self._settings = settings
        self._registry = registry
        self._connect = connect
        self._clock = clock
        self._disk_usage = disk_usage
        self._walker = Walker(ARCHIVE_GLOBS, settings.exclude_globs, settings.excluded_folders)

    def plan(self, roots: Sequence[Path] | None = None) -> ArchivePlan:
        """What a run would do under ``roots`` (default: the configured folders). Writes nothing."""
        folders = self._settings.roots if roots is None else tuple(roots)
        conn = self._connect()
        try:
            return self._plan_folders(ArchiveExtractionRepository(conn), folders)
        finally:
            conn.close()

    def extract(
        self,
        plan: ArchivePlan,
        *,
        progress: Callable[[ArchiveProgress], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> ArchiveRunSummary:
        """Extract the archives of ``plan``. Each outcome is recorded as it happens."""
        conn = self._connect()
        try:
            run = ExtractRun(
                walker=self._walker,
                registry=self._registry,
                conn=conn,
                clock=self._clock,
                disk_usage=self._disk_usage,
                limits=self._settings.archives,
                progress=progress,
                cancel=cancel,
            )
            return run.run(plan)
        finally:
            conn.close()

    def _plan_folders(
        self, repo: ArchiveExtractionRepository, folders: Sequence[Path]
    ) -> ArchivePlan:
        items: list[PlannedArchive] = []
        unreadable = 0
        for folder in folders:
            try:
                for event in scan_archives(self._walker, self._registry, folder):
                    if isinstance(event, WalkError):
                        unreadable += 1
                        continue
                    try:
                        items.append(plan_item(repo, event))
                    except READ_ERRORS:
                        unreadable += 1
            except RootOfflineError:
                unreadable += 1
        return ArchivePlan(items=tuple(items), unreadable=unreadable)
