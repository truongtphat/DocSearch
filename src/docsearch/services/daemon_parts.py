"""The optional parts of the indexer daemon, built from the settings (M6-T02, M6-T04).

Split out of ``daemon.py``, which re-exports the names.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.jobs.autopause import AutoPauseRunner
from docsearch.platform.power import PowerProbe
from docsearch.scanning.watcher import FolderWatcher
from docsearch.services.daemon_protocols import WatchSource
from docsearch.services.indexing import open_default_index


def build_watcher(settings: Settings, roots: Sequence[Path]) -> WatchSource | None:
    """The folder watcher for ``roots`` when ``watch_folders`` is on; None switches it off."""
    if not settings.watch_folders:
        return None
    return FolderWatcher(roots)


def build_auto_pause(settings: Settings) -> AutoPauseRunner | None:
    """The auto-pause runner when ``auto_pause`` is on; None switches it off (M6-T04)."""
    if not settings.auto_pause:
        return None
    return AutoPauseRunner(
        open_default_index,
        PowerProbe().read,
        cpu_limit=float(settings.auto_pause_cpu_percent),
    )
