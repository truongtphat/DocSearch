"""Archive extraction (M9-T06, M9-T07, D-073): readers, safety checks and atomic writing.

Readers are plugins: ``builtin_archive_readers()`` lists the ones shipped with the app.
Nothing here opens an archive for writing; extracted files only appear inside a new folder.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from docsearch.archives.base import HEAD_BYTES, ArchiveReader, ArchiveRegistry
from docsearch.archives.safety import (
    MemberTotals,
    check_free_space,
    check_members,
    safe_relative_path,
)
from docsearch.archives.sevenzip_reader import SevenZipReader
from docsearch.archives.sevenzip_tool import find_7z
from docsearch.archives.writer import (
    extract_atomically,
    partial_dir_for,
    remove_partial,
    write_member,
)
from docsearch.archives.zip_reader import ZipReader
from docsearch.common.paths import resource_dir
from docsearch.domain.enums import ArchiveKind


def _default_locate_7z() -> Path | None:
    return find_7z(resource_dir(), os.environ)


def builtin_archive_readers(
    locate_7z: Callable[[], Path | None] | None = None,
) -> ArchiveRegistry:
    """The registry of archive readers shipped with DocSearch: ZIP, 7z and RAR.

    7z and RAR need the 7-Zip program; ``locate_7z`` returns its path or ``None`` (default: the
    bundled copy, then the PATH and Program Files). Without it those archives fail with
    ``archive_tool_missing`` and ZIP still works.
    """
    locate = locate_7z or _default_locate_7z
    return ArchiveRegistry(
        (
            ZipReader(),
            SevenZipReader(ArchiveKind.SEVEN_ZIP, locate),
            SevenZipReader(ArchiveKind.RAR, locate),
        )
    )


__all__ = [
    "HEAD_BYTES",
    "ArchiveReader",
    "ArchiveRegistry",
    "MemberTotals",
    "SevenZipReader",
    "ZipReader",
    "builtin_archive_readers",
    "check_free_space",
    "check_members",
    "extract_atomically",
    "find_7z",
    "partial_dir_for",
    "remove_partial",
    "safe_relative_path",
    "write_member",
]
