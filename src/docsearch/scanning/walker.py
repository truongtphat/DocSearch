"""Streaming folder walker: the only code that lists directories.

``Walker.walk`` yields one ``WalkEntry`` per candidate file and one ``WalkError`` per
problem. It never opens files, never recurses and never builds a list of all files:
memory is bounded by the depth of the tree and the width of the widest directory.
"""

from __future__ import annotations

import errno
import fnmatch
import logging
import os
from collections import deque
from collections.abc import Generator, Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import RootOfflineError
from docsearch.common.fs import is_temp_office_file, to_os_path
from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason

log = logging.getLogger("docsearch.scanning")

_FILE_ATTRIBUTE_HIDDEN = 0x2
_WINERR_ACCESS_DENIED = frozenset({5, 13})
_WINERR_SHARING_VIOLATION = frozenset({32, 33})
_WINERR_FILENAME_TOO_LONG = 206

# (st_dev, st_ino) identifies a directory; used for loop protection.
_DirKey = tuple[int, int]


@dataclass(frozen=True, slots=True)
class WalkEntry:
    """A candidate file found by the walker. The file has not been opened."""

    path: Path
    size: int
    mtime_ns: int


@dataclass(frozen=True, slots=True)
class WalkError:
    """A file or folder the walker could not read. ``message`` holds no document text."""

    path: Path
    reason: FailureReason
    message: str


WalkEvent = WalkEntry | WalkError


def classify_os_error(exc: OSError) -> FailureReason:
    """Map an OS error raised while scanning to a stable failure code."""
    winerror: int | None = getattr(exc, "winerror", None)
    # Sharing/lock violations (32, 33) arrive as PermissionError, so test them first.
    if winerror in _WINERR_SHARING_VIOLATION:
        return FailureReason.LOCKED
    if isinstance(exc, PermissionError) or winerror in _WINERR_ACCESS_DENIED:
        return FailureReason.PERMISSION_DENIED
    if winerror == _WINERR_FILENAME_TOO_LONG or exc.errno == errno.ENAMETOOLONG:
        return FailureReason.PATH_TOO_LONG
    return FailureReason.INTERNAL_ERROR


def _error_event(path: Path, exc: OSError) -> WalkError:
    return WalkError(path, classify_os_error(exc), exc.strerror or type(exc).__name__)


def _is_hidden(st: os.stat_result) -> bool:
    """True for a hidden entry. The system mark alone does not count (M10-T08, D-078).

    Windows marks folders with a custom icon as system, so ordinary document folders carry it.
    Windows' own protected files are hidden as well as system, so they are still skipped.
    """
    attributes: int = getattr(st, "st_file_attributes", 0)
    return bool(attributes & _FILE_ATTRIBUTE_HIDDEN)


def _directory_key(directory: Path) -> _DirKey | None:
    """Return the identity of a directory, or None when the OS gives no usable inode."""
    st = Path(to_os_path(directory)).stat()
    if st.st_ino == 0:
        return None
    return (st.st_dev, st.st_ino)


def _sort_key(entry: os.DirEntry[str]) -> tuple[str, str]:
    return entry.name.casefold(), entry.name


def _read_sorted_entries(directory: Path) -> list[os.DirEntry[str]]:
    """Read one directory fully, sorted by lower-cased name, and close the iterator."""
    with os.scandir(to_os_path(directory)) as iterator:
        return sorted(iterator, key=_sort_key)


def _matches_any(text: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(text, pattern) for pattern in patterns)


class Walker:
    """Walks source roots and streams ``WalkEvent`` values in a deterministic order."""

    def __init__(
        self,
        include_globs: Sequence[str],
        exclude_globs: Sequence[str] = (),
        excluded_folders: Sequence[str] = (),
    ) -> None:
        self._include = tuple(pattern.casefold() for pattern in include_globs)
        self._exclude = tuple(pattern.casefold() for pattern in exclude_globs)
        self._excluded_folders = frozenset(name.casefold() for name in excluded_folders)

    @classmethod
    def from_settings(cls, settings: Settings) -> Walker:
        """Build a walker from the user's settings (roots are passed to ``walk``)."""
        return cls(settings.include_globs, settings.exclude_globs, settings.excluded_folders)

    def check_root(self, root: Path) -> None:
        """Raise ``RootOfflineError`` if ``root`` is missing, not a folder or unreadable."""
        os_path = to_os_path(root)
        if not Path(os_path).is_dir():
            raise RootOfflineError("source folder is missing or not a folder", path=root)
        try:
            with os.scandir(os_path):
                pass
        except OSError as exc:
            raise RootOfflineError("source folder is not readable", path=root) from exc

    def walk(self, roots: Iterable[Path]) -> Iterator[WalkEvent]:
        """Yield events for every root in turn.

        An offline root raises ``RootOfflineError`` before anything from that root is
        yielded. Every other problem is yielded as a ``WalkError`` and the walk goes on.
        """
        visited: set[_DirKey] = set()
        for root in roots:
            self.check_root(root)
            yield from self._walk_tree(root, visited)

    def _walk_tree(self, root: Path, visited: set[_DirKey]) -> Iterator[WalkEvent]:
        # Explicit stack: each level holds the sub-folders still to visit in one folder.
        levels: list[deque[Path]] = [deque([root])]
        while levels:
            pending = levels[-1]
            if not pending:
                levels.pop()
                continue
            subdirs = yield from self._visit_directory(pending.popleft(), visited)
            if subdirs:
                levels.append(deque(subdirs))

    def _visit_directory(
        self, directory: Path, visited: set[_DirKey]
    ) -> Generator[WalkEvent, None, list[Path]]:
        try:
            key = _directory_key(directory)
        except OSError as exc:
            yield _error_event(directory, exc)
            return []
        if key is not None:
            if key in visited:
                return []
            visited.add(key)
        try:
            entries = _read_sorted_entries(directory)
        except OSError as exc:
            yield _error_event(directory, exc)
            return []
        subdirs = yield from self._visit_entries(directory, entries)
        return subdirs

    def _visit_entries(
        self, directory: Path, entries: list[os.DirEntry[str]]
    ) -> Generator[WalkEvent, None, list[Path]]:
        subdirs: list[Path] = []
        for entry in entries:
            path = directory / entry.name
            try:
                is_dir = entry.is_dir()
            except OSError as exc:
                yield _error_event(path, exc)
                continue
            if is_dir:
                if entry.name.casefold() in self._excluded_folders:
                    continue
                try:
                    st = entry.stat()
                except OSError as exc:
                    yield _error_event(path, exc)
                    continue
                if _is_hidden(st):
                    log.info("skipped hidden folder: %s", path)
                else:
                    subdirs.append(path)
                continue
            event = self._file_event(entry, path)
            if event is not None:
                yield event
        return subdirs

    def _file_event(self, entry: os.DirEntry[str], path: Path) -> WalkEvent | None:
        """Return the event for a file, or None when the file is not a candidate."""
        name = entry.name.casefold()
        if is_temp_office_file(entry.name) or not _matches_any(name, self._include):
            return None
        if _matches_any(name, self._exclude):
            return None
        if _matches_any(path.as_posix().casefold(), self._exclude):
            return None
        try:
            st = entry.stat()
        except OSError as exc:
            return _error_event(path, exc)
        if _is_hidden(st):
            log.info("skipped hidden file: %s", path)
            return None
        return WalkEntry(path, st.st_size, st.st_mtime_ns)
