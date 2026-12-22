"""View model of the first-run wizard (M5-T08, M14-T18). No Qt.

The wizard asks for the language and the source folders. Finishing writes both through the config
layer (the ``save`` callable) in one save and starts the indexer. Cancelling writes nothing and puts
back the language of the settings. ``needs_wizard`` says when the wizard is shown.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerControl
from docsearch.gui.viewmodels.source_folders import SourceFolders

SAVE_FAILED_KEY = "wizard.save_failed"


@dataclass(frozen=True)
class SuggestedFolder:
    """A folder the wizard offers as a check box: the catalog key of its name and its path."""

    name_key: str
    path: Path


def needs_wizard(settings: Settings, index_exists: bool) -> bool:
    """True on the first run: no source folder is configured, or no index exists yet."""
    return not settings.roots or not index_exists


class WizardViewModel:
    """The language and folders the user picked, and what finishing the wizard does.

    ``catalog`` (optional) is switched when the language changes, so every text follows at once.
    ``suggested`` are the folders offered as check boxes; the ones that do not exist are left out.
    """

    def __init__(
        self,
        *,
        base: Settings,
        save: Callable[[Settings], None],
        indexer: IndexerControl,
        catalog: Catalog | None = None,
        suggested: Sequence[SuggestedFolder] = (),
    ) -> None:
        self._base = base
        self._save = save
        self._indexer = indexer
        self._catalog = catalog
        self._suggested = tuple(suggested)
        self._folders = SourceFolders(base.roots)
        self._language = base.ui_language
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

    @property
    def language(self) -> str:
        """Code of the language the wizard shows and will save."""
        return self._language

    @property
    def suggested(self) -> tuple[SuggestedFolder, ...]:
        """The suggested folders that exist now, in the order they were given."""
        return tuple(item for item in self._suggested if item.path.is_dir())

    def is_chosen(self, path: Path) -> bool:
        """True when ``path`` is one of the chosen folders."""
        return path in self._folders.folders

    def set_language(self, code: str) -> None:
        """Show the wizard in ``code`` now; the save keeps it only when the wizard finishes."""
        self._language = code
        self._show_language(code)

    def cancel(self) -> None:
        """Leave without saving: the language goes back to the one in the settings."""
        self._language = self._base.ui_language
        self._show_language(self._language)

    def add(self, path: Path) -> str | None:
        """Add a folder; returns the catalog key of the refusal, or ``None`` when added."""
        return self._folders.add(path)

    def remove(self, path: Path) -> None:
        """Remove a folder from the list."""
        self._folders.remove(path)

    def finish(self) -> bool:
        """Save the folders and the language in one save, then start the indexer.

        False (and nothing written, nothing started) when no folder is chosen or the save fails.
        """
        if not self.can_finish:
            return False
        settings = replace(self._base, roots=self._folders.folders, ui_language=self._language)
        try:
            self._save(settings)
        except ConfigError:
            self._error = SAVE_FAILED_KEY
            return False
        self._base = settings
        self._error = None
        self._indexer.start()
        return True

    def _show_language(self, code: str) -> None:
        if self._catalog is not None and self._catalog.language != code:
            self._catalog.set_language(code)
