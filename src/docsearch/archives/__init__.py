"""Archive extraction (M9-T06, D-073): readers, safety checks and atomic writing.

Readers are plugins: ``builtin_archive_readers()`` lists the ones shipped with the app.
Nothing here opens an archive for writing; extracted files only appear inside a new folder.
"""

from __future__ import annotations

from docsearch.archives.base import HEAD_BYTES, ArchiveReader, ArchiveRegistry
from docsearch.archives.safety import (
    MemberTotals,
    check_free_space,
    check_members,
    safe_relative_path,
)
from docsearch.archives.writer import (
    extract_atomically,
    partial_dir_for,
    remove_partial,
    write_member,
)
from docsearch.archives.zip_reader import ZipReader


def builtin_archive_readers() -> ArchiveRegistry:
    """The registry of archive readers shipped with DocSearch (ZIP; 7-Zip readers in M9-T07)."""
    return ArchiveRegistry((ZipReader(),))


__all__ = [
    "HEAD_BYTES",
    "ArchiveReader",
    "ArchiveRegistry",
    "MemberTotals",
    "ZipReader",
    "builtin_archive_readers",
    "check_free_space",
    "check_members",
    "extract_atomically",
    "partial_dir_for",
    "remove_partial",
    "safe_relative_path",
    "write_member",
]
