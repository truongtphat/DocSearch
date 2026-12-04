"""Change detection: compare what the walker sees with what the index holds (M2-T07).

The detector reads only and writes nothing. For each root it runs three streaming passes:

1. Every file row of the root is stat-ed. Rows whose path is gone become *missing
   candidates*, held by content hash. Present rows are not kept.
2. The walker streams the folder. A path not in the index is new: it is hashed, and it is a
   move when its hash matches a missing candidate of this run, or a ``removed_files`` row of
   the last 30 days. A known path is hashed only when its size or mtime differs.
3. Candidates still missing become ``Deleted``, unless the root is offline (checked before
   and after the walk), in which case nothing is deleted.

Memory bound: only the missing candidates of one root are held, one small ``FileRecord``
each. The walker and the rows are streamed; events are yielded as soon as they are known.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import FileLockedError, RootOfflineError
from docsearch.common.fs import to_os_path
from docsearch.common.hashing import hash_file
from docsearch.domain.enums import FailureReason, FileState
from docsearch.domain.models import FileRecord, RemovedFileRecord
from docsearch.scanning.walker import WalkEntry, Walker, WalkError, classify_os_error

REMOVED_WINDOW = timedelta(days=30)
_MISSING_ERRORS = (FileNotFoundError, NotADirectoryError)


class FileIndex(Protocol):
    """Read side of the ``files`` repository used by the detector."""

    def get_by_path(self, path: Path) -> FileRecord | None: ...

    def iter_by_root(self, root_id: int) -> Iterator[FileRecord]: ...


class RemovedIndex(Protocol):
    """Read side of the ``removed_files`` repository used by the detector."""

    def find_latest_by_hash(self, content_hash: str) -> RemovedFileRecord | None: ...


@dataclass(frozen=True, slots=True)
class Observed:
    """A file as found on disk. ``hash`` is the content hash; for an offline row whose stat
    matches again it is the stored hash, because nothing was read."""

    path: Path
    size: int
    mtime_ns: int
    hash: str | None


@dataclass(frozen=True, slots=True)
class New:
    """A path not in the index. Its content was hashed; the caller extracts it."""

    observed: Observed


@dataclass(frozen=True, slots=True)
class Changed:
    """Size or mtime differ and the hash differs: the caller replaces the file's pages."""

    record: FileRecord
    observed: Observed


@dataclass(frozen=True, slots=True)
class Touched:
    """Size or mtime differ but the content is the same: the caller updates metadata only."""

    record: FileRecord
    observed: Observed


@dataclass(frozen=True, slots=True)
class Moved:
    """Same content at a new path.

    ``from_record`` is the old row when it was missing in this run. It is ``None`` when the
    text comes from a ``removed_files`` row of the last 30 days (the old row is gone).
    """

    from_record: FileRecord | None
    observed: Observed


@dataclass(frozen=True, slots=True)
class Deleted:
    """A stored path is missing on an online root: remove its pages from search."""

    record: FileRecord


@dataclass(frozen=True, slots=True)
class RootOffline:
    """The root cannot be reached: nothing under it is deleted in this run."""

    root: Path


ChangeEvent = New | Changed | Touched | Moved | Deleted | RootOffline
ChangeItem = ChangeEvent | WalkError


def _is_missing(path: Path) -> bool:
    try:
        Path(to_os_path(path)).stat()
    except _MISSING_ERRORS:
        return True
    except OSError:
        return False
    return False


def _same_stat(record: FileRecord, entry: WalkEntry) -> bool:
    return record.size == entry.size and record.mtime_ns == entry.mtime_ns


class _MissingFiles:
    """Missing candidates of one root, indexed by hash. Holds only those rows."""

    def __init__(self) -> None:
        self._records: dict[int, FileRecord] = {}
        self._ids_by_hash: dict[str, list[int]] = {}

    def add(self, record: FileRecord) -> None:
        if record.id is None:
            raise ValueError("missing candidates must come from the database")
        self._records[record.id] = record
        if record.hash is not None:
            self._ids_by_hash.setdefault(record.hash, []).append(record.id)

    def take_for_hash(self, digest: str) -> FileRecord | None:
        """Remove and return one missing candidate with this hash, or ``None``."""
        ids = self._ids_by_hash.get(digest)
        if not ids:
            return None
        record_id = ids.pop(0)
        if not ids:
            del self._ids_by_hash[digest]
        return self._records.pop(record_id)

    def remaining(self) -> Iterator[FileRecord]:
        yield from self._records.values()


class ChangeDetector:
    """Yields change events for one root. Dependencies are injected (no global state)."""

    def __init__(
        self,
        walker: Walker,
        files: FileIndex,
        removed: RemovedIndex,
        *,
        now: Callable[[], datetime],
        hasher: Callable[[Path], str] = hash_file,
    ) -> None:
        self._walker = walker
        self._files = files
        self._removed = removed
        self._now = now
        self._hasher = hasher

    def detect(self, root: Path, root_id: int) -> Iterator[ChangeItem]:
        """Stream the changes of ``root`` (stored as ``root_id``) against the index."""
        if not self._root_online(root):
            yield RootOffline(root)
            return
        missing = self._find_missing(root_id)
        for item in self._walk_root(root):
            if isinstance(item, WalkError):
                yield item
            else:
                yield from self._classify(item, missing)
        if not self._root_online(root):
            yield RootOffline(root)
            return
        for record in missing.remaining():
            yield Deleted(record)

    def _root_online(self, root: Path) -> bool:
        try:
            self._walker.check_root(root)
        except RootOfflineError:
            return False
        return True

    def _walk_root(self, root: Path) -> Iterator[WalkEntry | WalkError]:
        try:
            yield from self._walker.walk([root])
        except RootOfflineError:
            return

    def _find_missing(self, root_id: int) -> _MissingFiles:
        missing = _MissingFiles()
        for record in self._files.iter_by_root(root_id):
            if _is_missing(record.path):
                missing.add(record)
        return missing

    def _classify(self, entry: WalkEntry, missing: _MissingFiles) -> Iterator[ChangeItem]:
        record = self._files.get_by_path(entry.path)
        if record is None:
            yield from self._new_path(entry, missing)
        elif _same_stat(record, entry) and record.state is not FileState.OFFLINE:
            return
        elif _same_stat(record, entry):
            yield Touched(record, Observed(entry.path, entry.size, entry.mtime_ns, record.hash))
        else:
            yield from self._known_path(record, entry)

    def _new_path(self, entry: WalkEntry, missing: _MissingFiles) -> Iterator[ChangeItem]:
        digest = self._hash(entry.path)
        if isinstance(digest, WalkError):
            yield digest
            return
        observed = Observed(entry.path, entry.size, entry.mtime_ns, digest)
        same_run = missing.take_for_hash(digest)
        if same_run is not None:
            yield Moved(same_run, observed)
        elif self._recently_removed(digest):
            yield Moved(None, observed)
        else:
            yield New(observed)

    def _known_path(self, record: FileRecord, entry: WalkEntry) -> Iterator[ChangeItem]:
        digest = self._hash(entry.path)
        if isinstance(digest, WalkError):
            yield digest
            return
        observed = Observed(entry.path, entry.size, entry.mtime_ns, digest)
        if digest == record.hash:
            yield Touched(record, observed)
        else:
            yield Changed(record, observed)

    def _hash(self, path: Path) -> str | WalkError:
        """Return the content hash, or a ``WalkError`` when the file cannot be read."""
        try:
            return self._hasher(path)
        except FileLockedError:
            # open_readonly turns a refused open into FileLockedError (not an OSError).
            return WalkError(path, FailureReason.LOCKED, "file is locked or access is denied")
        except PermissionError:
            # The open worked, so a refusal while reading is a byte-range lock (as in sniff).
            return WalkError(path, FailureReason.LOCKED, "file is locked or access is denied")
        except OSError as exc:
            return WalkError(path, classify_os_error(exc), exc.strerror or type(exc).__name__)

    def _recently_removed(self, digest: str) -> bool:
        removed = self._removed.find_latest_by_hash(digest)
        return removed is not None and removed.removed_at >= self._now() - REMOVED_WINDOW
