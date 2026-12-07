"""Finding archives and deciding what to do with each one (M9-T08, D-073).

``scan_archives`` streams the walker's events for one folder; only files the registry accepts
become candidates, and partial folders are skipped. ``plan_item`` picks the action for one
candidate from its record in the index. Nothing here writes: archives are read (head bytes,
hash) and the index is queried.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from docsearch.archives.base import HEAD_BYTES, ArchiveReader, ArchiveRegistry
from docsearch.archives.writer import PARTIAL_PREFIX
from docsearch.common.errors import FileLockedError
from docsearch.common.fs import open_readonly, to_os_path
from docsearch.common.hashing import hash_file
from docsearch.domain.archives import ArchiveState, PlanAction, PlannedArchive
from docsearch.domain.enums import FailureReason
from docsearch.index.archive_repository import ArchiveExtractionRepository
from docsearch.scanning.walker import WalkEntry, Walker, WalkError, classify_os_error

ARCHIVE_GLOBS = ("*.zip", "*.7z", "*.rar")
# Errors that make one archive unreadable for planning; the rest of the run goes on.
READ_ERRORS = (OSError, FileLockedError)


@dataclass(frozen=True, slots=True)
class Candidate:
    """A file the walker found that the registry accepts as an archive."""

    entry: WalkEntry
    reader: ArchiveReader


def target_for(path: Path) -> Path:
    """The folder an archive is extracted into: next to it, named after its stem."""
    return path.parent / path.stem


def read_head(path: Path) -> bytes:
    """The first bytes of a file, read-only; the registry uses them to recognise archives."""
    with open_readonly(path) as handle:
        return handle.read(HEAD_BYTES)


def _in_partial_folder(path: Path, root: Path) -> bool:
    return any(part.startswith(PARTIAL_PREFIX) for part in path.relative_to(root).parent.parts)


def _classify(entry: WalkEntry, registry: ArchiveRegistry) -> Candidate | WalkError | None:
    try:
        head = read_head(entry.path)
    except FileLockedError as exc:
        return WalkError(entry.path, FailureReason.LOCKED, exc.message)
    except OSError as exc:
        return WalkError(entry.path, classify_os_error(exc), exc.strerror or type(exc).__name__)
    reader = registry.for_file(entry.path, head)
    return None if reader is None else Candidate(entry, reader)


def scan_archives(
    walker: Walker, registry: ArchiveRegistry, root: Path
) -> Iterator[Candidate | WalkError]:
    """Stream the archives under ``root``. Unreadable files come out as ``WalkError``.

    ``RootOfflineError`` from the walker propagates unchanged; the caller decides what an
    offline root means.
    """
    for event in walker.walk((root,)):
        if isinstance(event, WalkError):
            yield event
            continue
        if _in_partial_folder(event.path, root):
            continue
        outcome = _classify(event, registry)
        if outcome is not None:
            yield outcome


def _decide(
    repo: ArchiveExtractionRepository, path: Path, size: int, mtime_ns: int, target: Path
) -> PlanAction:
    record = repo.get(path)
    if record is not None and record.state is ArchiveState.DONE:
        if record.size == size and record.mtime_ns == mtime_ns:
            return PlanAction.SKIP_DONE
        if record.hash == hash_file(path):
            return PlanAction.SKIP_DONE
        return PlanAction.CHANGED
    if os.path.lexists(to_os_path(target)):
        return PlanAction.SKIP_TARGET_EXISTS
    return PlanAction.EXTRACT


def plan_item(
    repo: ArchiveExtractionRepository, candidate: Candidate, depth: int = 0
) -> PlannedArchive:
    """The plan entry for one candidate. May raise ``READ_ERRORS`` when hashing fails."""
    entry = candidate.entry
    target = target_for(entry.path)
    action = _decide(repo, entry.path, entry.size, entry.mtime_ns, target)
    return PlannedArchive(
        path=entry.path,
        kind=candidate.reader.kind,
        size=entry.size,
        mtime_ns=entry.mtime_ns,
        target=target,
        action=action,
        depth=depth,
    )
