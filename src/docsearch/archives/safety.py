"""Checks run on an archive listing before anything is written (D-073).

Every rule here refuses the whole archive: a member that fails a check stops the extraction
before the first byte is written. Error messages never contain member contents.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from docsearch.common.errors import (
    ArchiveEncryptedError,
    ArchiveTooLargeError,
    ArchiveUnsafePathError,
    DiskFullError,
)
from docsearch.common.fs import to_os_path
from docsearch.domain.archives import ArchiveLimits, ArchiveMember

_FORBIDDEN_CHARS = frozenset('<>"|?*:')
_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)
_CONTROL_LIMIT = 0x20


@dataclass(frozen=True)
class MemberTotals:
    """What a checked listing contains."""

    files: int
    folders: int
    total_bytes: int


def _has_unsafe_char(part: str) -> bool:
    return any(char in _FORBIDDEN_CHARS or ord(char) < _CONTROL_LIMIT for char in part)


def _check_part(part: str, name: str) -> None:
    if part == "..":
        raise ArchiveUnsafePathError(f"archive member path goes up a folder: {name!r}")
    if _has_unsafe_char(part) or part[-1:] in {" ", "."}:
        raise ArchiveUnsafePathError(f"archive member name is not allowed on Windows: {name!r}")
    if part.split(".", 1)[0].upper() in _RESERVED_NAMES:
        raise ArchiveUnsafePathError(f"archive member name is reserved on Windows: {name!r}")


def safe_relative_path(name: str) -> PurePosixPath:
    """Return ``name`` as a relative path that can be created under a folder, or refuse it.

    Backslashes become ``/``. Refused: empty names, absolute paths, drive letters, ``..``,
    characters Windows forbids, control characters, names ending in a space or a dot and
    reserved device names (``CON``, ``LPT1``…). ``.`` parts are dropped.
    """
    text = name.replace("\\", "/")
    if text.startswith("/"):
        raise ArchiveUnsafePathError(f"archive member path is absolute: {name!r}")
    parts = [part for part in text.rstrip("/").split("/") if part not in {"", "."}]
    if not parts:
        raise ArchiveUnsafePathError("archive member has an empty path")
    if len(parts[0]) == 2 and parts[0][1] == ":":
        raise ArchiveUnsafePathError(f"archive member path has a drive letter: {name!r}")
    for part in parts:
        _check_part(part, name)
    return PurePosixPath(*parts)


def _check_one(member: ArchiveMember, seen: set[str]) -> PurePosixPath:
    rel = safe_relative_path(member.name)
    if member.is_link:
        raise ArchiveUnsafePathError(f"archive member is a link: {member.name!r}")
    if member.encrypted:
        raise ArchiveEncryptedError("archive is password protected")
    if not member.is_dir:
        key = rel.as_posix().casefold()
        if key in seen:
            raise ArchiveUnsafePathError(f"two archive files have the same name: {member.name!r}")
        seen.add(key)
    return rel


def _check_budget(total: int, archive_size: int, limits: ArchiveLimits) -> None:
    if total > limits.max_total_bytes:
        raise ArchiveTooLargeError("archive holds more uncompressed data than allowed")
    if archive_size > 0 and total > limits.max_ratio * archive_size:
        raise ArchiveTooLargeError("archive compression ratio is too high (possible zip bomb)")


def check_members(
    members: Iterable[ArchiveMember], archive_size: int, limits: ArchiveLimits
) -> MemberTotals:
    """Check a listing once, stopping at the first problem, and return its totals.

    Refuses unsafe paths, links, duplicate file names (case-insensitive), encrypted members,
    too many members, too many uncompressed bytes and a ratio above ``limits.max_ratio``.
    The listing is consumed as a stream; limits are checked while it is read.
    """
    seen: set[str] = set()
    files = folders = total = count = 0
    for count, member in enumerate(members, start=1):
        if count > limits.max_members:
            raise ArchiveTooLargeError("archive has too many members")
        _check_one(member, seen)
        if member.is_dir:
            folders += 1
        else:
            files += 1
        total += member.size
        _check_budget(total, archive_size, limits)
    return MemberTotals(files=files, folders=folders, total_bytes=total)


def check_free_space(
    folder: Path,
    needed: int,
    margin: float,
    disk_usage: Callable[[str], Any] = shutil.disk_usage,
) -> None:
    """Raise ``DiskFullError`` unless ``needed`` bytes plus ``margin`` fit on the folder's drive."""
    usage = disk_usage(to_os_path(folder))
    if usage.free < needed * (1 + margin):
        raise DiskFullError("not enough free disk space for the extraction", path=folder)
