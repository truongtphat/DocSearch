"""The source folders the wizard and the settings window edit (M5-T08). No Qt.

A folder is accepted when it exists, is not already in the list and is neither inside nor
around a folder already in the list. The rules return catalog keys, so the views show the
text in the language in use.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

FOLDER_MISSING = "folder.missing"
FOLDER_DUPLICATE = "folder.duplicate"
FOLDER_NESTED = "folder.nested"


def _same_place(first: Path, second: Path) -> bool:
    return first.resolve() == second.resolve()


def _inside(inner: Path, outer: Path) -> bool:
    return inner.resolve().is_relative_to(outer.resolve())


def overlap_problem(first: Path, second: Path) -> str | None:
    """Catalog key when ``first`` and ``second`` are the same folder or one holds the other."""
    if _same_place(first, second):
        return FOLDER_DUPLICATE
    if _inside(first, second) or _inside(second, first):
        return FOLDER_NESTED
    return None


def folder_problem(existing: Sequence[Path], candidate: Path) -> str | None:
    """Catalog key of why ``candidate`` cannot be added to ``existing``; ``None`` when it can."""
    if not candidate.is_dir():
        return FOLDER_MISSING
    for item in existing:
        problem = overlap_problem(candidate, item)
        if problem is not None:
            return problem
    return None


def first_overlap(folders: Iterable[Path]) -> str | None:
    """Catalog key of the first pair of folders that overlap; ``None`` when none does."""
    items = list(folders)
    for index, item in enumerate(items):
        for other in items[index + 1 :]:
            problem = overlap_problem(item, other)
            if problem is not None:
                return problem
    return None


class SourceFolders:
    """An ordered list of folders with the add and remove rules applied."""

    def __init__(self, folders: Iterable[Path] = ()) -> None:
        self._folders: list[Path] = list(folders)

    @property
    def folders(self) -> tuple[Path, ...]:
        """The folders in the order they were added."""
        return tuple(self._folders)

    def add(self, candidate: Path) -> str | None:
        """Add ``candidate``; returns the catalog key of the refusal, or ``None`` when added."""
        problem = folder_problem(self._folders, candidate)
        if problem is None:
            self._folders.append(candidate)
        return problem

    def remove(self, candidate: Path) -> None:
        """Remove ``candidate`` when it is in the list; other folders are kept."""
        self._folders = [item for item in self._folders if item != candidate]
