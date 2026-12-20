"""Short folder labels for the result rows (M14-T09). Pure: no file access, no Qt.

A folder shows relative to the watched folder that holds it, for example ``Hợp đồng\\2024``; the
full path is the tooltip. The watched folder's own name is left out, except for the folder itself.
Roots may be nested or overlapping: the deepest root that holds the folder is used. Compares are
case-insensitive, as Windows paths are. A folder under no root shows its full path.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath


@dataclass(frozen=True, slots=True)
class FolderLabel:
    """``text`` is the shown label; ``full`` is the complete path for the tooltip."""

    text: str
    full: str


def _key(path: Path) -> tuple[str, ...]:
    """The parts of ``path`` compared without case; trailing separators are not parts."""
    return tuple(part.casefold() for part in PureWindowsPath(str(path)).parts)


def full_path_label(folder: Path) -> FolderLabel:
    """The label used when no watched folders are known: the full path."""
    return FolderLabel(text=str(folder), full=str(folder))


def same_folder(first: Path, second: Path) -> bool:
    """True when both paths name the same folder, ignoring case and trailing separators."""
    return _key(first) == _key(second)


def _held_by(folder: Path, root: Path) -> bool:
    """True when ``root`` is ``folder`` or one of its parents."""
    root_key = _key(root)
    return _key(folder)[: len(root_key)] == root_key and len(root_key) > 0


def _deepest_root(folder: Path, roots: Iterable[Path]) -> Path | None:
    """The root that holds ``folder`` with the most parts; the first one wins a tie."""
    best: Path | None = None
    for root in roots:
        if _held_by(folder, root) and (best is None or len(_key(root)) > len(_key(best))):
            best = root
    return best


def _name_of(root: Path, names: Mapping[str, str]) -> str | None:
    """The display name stored for ``root`` (its path text compared without case), if any."""
    for text, name in names.items():
        if same_folder(Path(text), root) and name.strip():
            return name.strip()
    return None


def _base_text(root: Path, names: Mapping[str, str]) -> str:
    """The label of a root: its display name, else its last segment, else the drive or root."""
    name = _name_of(root, names)
    if name is not None:
        return name
    return root.name or str(root)


def short_label(path: Path, roots: Iterable[Path], names: Mapping[str, str]) -> FolderLabel:
    """The label of ``path`` (a folder) relative to the deepest root that holds it.

    ``names`` maps a root's path text to its display name. A path equal to a root shows the
    root's display name, or its last segment when it has none.
    """
    full = str(path)
    root = _deepest_root(path, roots)
    if root is None:
        return full_path_label(path)
    rest = PureWindowsPath(str(path)).parts[len(_key(root)) :]
    if not rest:
        return FolderLabel(text=_base_text(root, names), full=full)
    return FolderLabel(text=str(PureWindowsPath(*rest)), full=full)
