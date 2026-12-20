"""View model of the folder pane on the search tab (M14-T09). No Qt: the view draws its state.

The pane lists the watched folders and, lazily, their subfolders. One folder at a time may be
chosen: the choice is the search's folder filter (``SearchViewModel.set_folder``), so the results
equal the CLI ``--folder`` filter. Display names of the watched folders are saved through the
``save_names`` callable. The watched folders and their names are read by :meth:`refresh`, not on
every change, so the search does not read the config file each time it changes.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.config.settings import Settings
from docsearch.domain.folder_label import FolderLabel, same_folder, short_label
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.services.folder_tree import FolderTree

_LOG = logging.getLogger(__name__)

NamePairs = tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class FolderPaneWiring:
    """What the search tab needs for the pane: the view model, the remembered open state and card
    widths (``None`` / empty when not decided yet), and the savers of a change."""

    view_model: FolderPaneViewModel
    is_open: bool | None = None
    remember_open: Callable[[bool], None] | None = None
    sizes: tuple[int, ...] = ()
    remember_sizes: Callable[[tuple[int, ...]], None] | None = None


class FolderPaneViewModel:
    """The watched folders, their subfolders, the selected folder and the display names."""

    def __init__(
        self,
        *,
        search: SearchViewModel,
        tree: FolderTree,
        load: Callable[[], Settings],
        save_names: Callable[[NamePairs], None],
    ) -> None:
        self._search = search
        self._tree = tree
        self._load = load
        self._save_names = save_names
        self._roots: tuple[Path, ...] = ()
        self._names: NamePairs = ()
        self._changed: Observable[None] = Observable()
        self._unsubscribe = search.subscribe(lambda: self._changed.notify(None))
        self.refresh()

    # --- reading -----------------------------------------------------------------------------
    @property
    def roots(self) -> tuple[Path, ...]:
        """The watched folders, in the order of the settings."""
        return self._roots

    @property
    def selected(self) -> Path | None:
        """The folder the search is limited to; ``None`` means every folder."""
        return self._search.folder

    def label(self, folder: Path) -> FolderLabel:
        """The short label of a result's folder, relative to its watched folder (M14-T09)."""
        return short_label(folder, self._roots, dict(self._names))

    def children(self, folder: Path) -> tuple[Path, ...]:
        """The subfolders of ``folder``, one level down (lazy: read when the pane expands)."""
        return self._tree.children(folder)

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` when the selection or the names change; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    # --- changes -----------------------------------------------------------------------------
    def refresh(self) -> None:
        """Read the watched folders and the display names from the settings again."""
        settings = self._load()
        self._roots = settings.roots
        self._names = settings.folder_names
        self._changed.notify(None)

    def select(self, folder: Path | None) -> None:
        """Limit the search to ``folder`` (``None``: every folder) and search again."""
        if _same_choice(folder, self.selected):
            return
        self._search.set_folder(folder)
        self._search.run()

    def tick(self, folder: Path | None, checked: bool) -> None:
        """A check box of the pane changed. One folder at a time: ticking one selects it, and
        unticking the selected one clears the filter (``None`` is the "All folders" item)."""
        if checked:
            self.select(folder)
        elif folder is not None and _same_choice(folder, self.selected):
            self.select(None)

    def rename(self, root: Path, name: str | None) -> bool:
        """Give ``root`` a display name; ``None`` or a blank name removes it. Saved at once.

        Returns False when the config file could not be written (the names stay as they were).
        """
        updated = _with_name(self._names, root, (name or "").strip())
        try:
            self._save_names(updated)
        except DocSearchError:
            _LOG.warning("folder name not saved")
            return False
        self._names = updated
        self._changed.notify(None)
        return True

    def dispose(self) -> None:
        """Stop listening to the search view model (the window is closing)."""
        self._unsubscribe()


def _same_choice(first: Path | None, second: Path | None) -> bool:
    """Two selections of the pane are the same: both "All folders", or the same folder."""
    if first is None or second is None:
        return first is second
    return same_folder(first, second)


def _with_name(names: NamePairs, root: Path, name: str) -> NamePairs:
    """``names`` without the entry of ``root``, plus ``name`` for it when ``name`` is not blank."""
    kept = tuple((text, value) for text, value in names if not same_folder(Path(text), root))
    if not name:
        return kept
    return (*kept, (str(root), name))
