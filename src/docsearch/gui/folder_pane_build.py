"""Builds the folder pane's wiring for the search tab (M14-T09): the view model with the file
system tree, and the savers of the pane's state, its display names and the card widths. The
config file is read and written only through the config savers and loaders."""

from __future__ import annotations

from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.gui.config_io import (
    cards_sizes_saver,
    config_loader,
    folder_names_saver,
    folder_pane_saver,
)
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneViewModel, FolderPaneWiring
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.services.folder_tree import FolderTree


def build_folder_pane(
    search: SearchViewModel, settings: Settings, config_file: Path | None
) -> FolderPaneWiring:
    """The folder pane for ``search``; the state it starts with is the one in ``settings``."""
    view_model = FolderPaneViewModel(
        search=search,
        tree=FolderTree(settings.excluded_folders),
        load=config_loader(config_file),
        save_names=folder_names_saver(config_file),
    )
    return FolderPaneWiring(
        view_model=view_model,
        is_open=settings.folder_pane_open,
        remember_open=folder_pane_saver(config_file),
        sizes=settings.cards_sizes,
        remember_sizes=cards_sizes_saver(config_file),
    )
