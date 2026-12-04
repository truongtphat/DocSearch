"""View model of the first-run wizard (M5-T08). No Qt.

The wizard asks only for the source folders. Finishing writes them through the config layer
(the ``save`` callable) and starts the indexer. ``needs_wizard`` says when the wizard is shown.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.source_folders import SourceFolders

SAVE_FAILED_KEY = "wizard.save_failed"


def needs_wizard(settings: Settings, index_exists: bool) -> bool:
    """True on the first run: no source folder is configured, or no index exists yet."""
    return not settings.roots or not index_exists


class WizardViewModel:
    """The folders the user picked, and what finishing the wizard does."""

    def __init__(
        self,
        *,
        base: Settings,
        save: Callable[[Settings], None],
        indexer: IndexerControl,
    ) -> None:
        self._base = base
        self._save = save
        self._indexer = indexer
        self._folders = SourceFolders(base.roots)
        self._error: str | None = None

    @property
    def roots(self) -> tuple[Path, ...]:
        """The folders chosen so far, in the order they were added."""
        return self._folders.folders

    @property
    def can_finish(self) -> bool:
        """True when at least one folder is chosen."""
        return bool(self._folders.folders)

    @property
    def error(self) -> str | None:
        """Catalog key of the last failed finish, or ``None``."""
        return self._error

    def add(self, path: Path) -> str | None:
        """Add a folder; returns the catalog key of the refusal, or ``None`` when added."""
        return self._folders.add(path)

    def remove(self, path: Path) -> None:
        """Remove a folder from the list."""
        self._folders.remove(path)

    def finish(self) -> bool:
        """Save the folders and start the indexer. False (and nothing written) when none chosen."""
        if not self.can_finish:
            return False
        settings = replace(self._base, roots=self._folders.folders)
        try:
            self._save(settings)
        except ConfigError:
            self._error = SAVE_FAILED_KEY
            return False
        self._base = settings
        self._error = None
        self._indexer.start()
        return True
