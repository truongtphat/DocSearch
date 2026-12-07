"""Writing extracted files: a partial folder, renamed when complete, never overwriting (D-073).

Only files inside a DocSearch partial folder are ever written. ``write_member`` is the only
place that writes extracted bytes, and it creates files with mode ``"xb"`` so an existing
file is never replaced.
"""

from __future__ import annotations

import errno
import os
import shutil
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Protocol

from docsearch.common.errors import (
    ArchiveTargetExistsError,
    ArchiveTooLargeError,
    DiskFullError,
)
from docsearch.common.fs import to_os_path

PARTIAL_PREFIX = ".~docsearch-"
PARTIAL_SUFFIX = ".partial"
COPY_CHUNK = 1 << 20
_EXISTS_ERRNOS = frozenset({errno.EEXIST, errno.ENOTEMPTY})


class ByteSource(Protocol):
    """Anything that yields bytes on ``read`` (a ZIP member, a file, a test buffer)."""

    def read(self, size: int, /) -> bytes:
        """Return up to ``size`` bytes; empty bytes at the end."""
        ...


def partial_dir_for(target: Path) -> Path:
    """The hidden temporary folder beside ``target`` that extraction writes into."""
    return target.parent / f"{PARTIAL_PREFIX}{target.name}{PARTIAL_SUFFIX}"


def remove_partial(target: Path) -> bool:
    """Remove the partial folder of ``target`` if it exists. Returns whether it did."""
    partial = partial_dir_for(target)
    if not os.path.lexists(to_os_path(partial)):
        return False
    shutil.rmtree(to_os_path(partial))
    return True


def extract_atomically(target: Path, fill: Callable[[Path], int]) -> int:
    """Run ``fill`` on an empty partial folder, then rename the folder to ``target``.

    Raises ``ArchiveTargetExistsError`` when ``target`` exists (nothing is created). When
    ``fill`` fails, the partial folder is removed and the error re-raised, so no ``target``
    appears after a failure. Returns what ``fill`` returned.
    """
    if os.path.lexists(to_os_path(target)):
        raise ArchiveTargetExistsError("a folder with this name already exists", path=target)
    remove_partial(target)
    partial = partial_dir_for(target)
    Path(to_os_path(partial)).mkdir()
    try:
        count = fill(partial)
    except BaseException:
        remove_partial(target)
        raise
    try:
        Path(to_os_path(partial)).rename(to_os_path(target))
    except OSError as exc:
        remove_partial(target)
        if isinstance(exc, FileExistsError) or exc.errno in _EXISTS_ERRNOS:
            raise ArchiveTargetExistsError(
                "a folder with this name appeared during extraction", path=target
            ) from exc
        raise
    return count


def _copy_limited(source: ByteSource, out: BinaryIO, max_bytes: int) -> int:
    written = 0
    while chunk := source.read(COPY_CHUNK):
        written += len(chunk)
        if written > max_bytes:
            raise ArchiveTooLargeError("archive member is larger than its listed size")
        out.write(chunk)
    return written


def write_member(dest_root: Path, rel: PurePosixPath, source: ByteSource, max_bytes: int) -> int:
    """Create ``rel`` under ``dest_root`` from ``source`` and return the bytes written.

    Parent folders are created. The file is opened with ``"xb"``: an existing file is never
    touched (``FileExistsError`` propagates before anything is removed). When more than
    ``max_bytes`` arrive the new file is deleted and ``ArchiveTooLargeError`` is raised.
    """
    target = dest_root.joinpath(*rel.parts)
    Path(to_os_path(target.parent)).mkdir(parents=True, exist_ok=True)
    # Only files created here are removed on failure; the open itself is outside the try.
    handle = open(to_os_path(target), "xb")  # noqa: SIM115, PTH123 - new file in partial folder
    try:
        with handle:
            return _copy_limited(source, handle, max_bytes)
    except BaseException as exc:
        Path(to_os_path(target)).unlink()
        if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
            raise DiskFullError("disk is full during extraction", path=target) from exc
        raise
