"""Lazy folder listing for the folder pane (M14-T09): one level of subfolders at a time.

Only directory names are read, with ``os.scandir``; no document is opened. Hidden names (starting
with a dot) and the excluded folder names of the settings are skipped. Symbolic links and
junctions are skipped too, so the listing never leaves a watched folder through them. An
unreadable folder gives no children; the pane shows it as a folder without subfolders.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

_HIDDEN_PREFIX = "."


class FolderTree:
    """Lists the subfolders of one folder, sorted case-insensitively, without the skipped ones."""

    def __init__(self, excluded: Iterable[str] = ()) -> None:
        self._excluded = frozenset(name.casefold() for name in excluded)

    def children(self, path: Path) -> tuple[Path, ...]:
        """The subfolders of ``path``; an unreadable or missing folder has none."""
        try:
            with os.scandir(path) as entries:
                found = [entry for entry in entries if self._wanted(entry)]
        except OSError:
            return ()
        found.sort(key=lambda entry: entry.name.casefold())
        return tuple(path / entry.name for entry in found)

    def _wanted(self, entry: os.DirEntry[str]) -> bool:
        """A real subfolder that is neither hidden nor excluded."""
        name = entry.name
        if name.startswith(_HIDDEN_PREFIX) or name.casefold() in self._excluded:
            return False
        if entry.is_symlink() or entry.is_junction():
            return False
        return _is_directory(entry)


def _is_directory(entry: os.DirEntry[str]) -> bool:
    try:
        return entry.is_dir(follow_symlinks=False)
    except OSError:
        return False
