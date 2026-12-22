"""Which folder a path is in, decided on path parts (M14-T24). Pure text: no disk access.

A folder contains a path when the folder's parts are the first parts of the path. ``D:\\A``
does not contain ``D:\\AB``, and no SQL ``LIKE`` is involved, so ``%`` and ``_`` in names are
plain characters. Parts are compared with :func:`os.path.normcase`, which folds case for
Windows paths (Vietnamese letters included). A folder that is offline still matches.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path


def path_key(path: Path) -> tuple[str, ...]:
    """The comparison key of ``path``: its parts, each normalised with ``normcase``."""
    return tuple(os.path.normcase(part) for part in path.parts)


class FolderSet:
    """A fixed set of folders with containment tests. Build it once, ask it many times."""

    def __init__(self, folders: Iterable[Path]) -> None:
        self._entries: tuple[tuple[tuple[str, ...], Path], ...] = tuple(
            (path_key(folder), folder) for folder in folders
        )

    def __len__(self) -> int:
        return len(self._entries)

    def containing(self, path: Path) -> Path | None:
        """The most specific folder of the set that holds ``path`` (itself included), or None."""
        key = path_key(path)
        best: Path | None = None
        best_depth = -1
        for folder_key, folder in self._entries:
            depth = len(folder_key)
            if depth > best_depth and key[:depth] == folder_key:
                best, best_depth = folder, depth
        return best

    def contains(self, path: Path) -> bool:
        """True when some folder of the set holds ``path`` (the folder itself included)."""
        return self.containing(path) is not None

    def has_same(self, path: Path) -> bool:
        """True when ``path`` is exactly one of the folders of the set."""
        key = path_key(path)
        return any(folder_key == key for folder_key, _folder in self._entries)
