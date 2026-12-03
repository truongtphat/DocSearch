"""Safe, read-only access to user files.

``open_readonly`` is the only function in the codebase that opens user files.
Originals are never written: the file is opened in binary read mode only.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from docsearch.common.errors import FileLockedError

LONG_PATH_THRESHOLD = 240
_TEMP_OFFICE_PATTERNS = ("~$*", ".~lock.*#", "*.tmp")
_WIN_LONG_PREFIX = "\\\\?\\"
_WIN_UNC_PREFIX = "\\\\"


def to_os_path(path: Path) -> str:
    """Return an absolute path string usable with OS file APIs.

    On Windows, paths of ``LONG_PATH_THRESHOLD`` characters or more get the extended
    ``\\\\?\\`` prefix (``\\\\?\\UNC\\`` for network shares) so they can exceed MAX_PATH.
    Elsewhere the plain absolute path is returned.
    """
    text = str(path.absolute())
    if os.name != "nt" or len(text) < LONG_PATH_THRESHOLD or text.startswith(_WIN_LONG_PREFIX):
        return text
    if text.startswith(_WIN_UNC_PREFIX):
        return _WIN_LONG_PREFIX + "UNC\\" + text[len(_WIN_UNC_PREFIX) :]
    return _WIN_LONG_PREFIX + text


@contextmanager
def open_readonly(path: Path) -> Iterator[BinaryIO]:
    """Open a user file for binary reading and close it on exit.

    This is the only function in the codebase that opens user files, and it never
    opens them for writing. A ``PermissionError`` (file locked or access denied) is
    raised as ``FileLockedError``; ``FileNotFoundError`` propagates unchanged.
    """
    try:
        # Read-only by construction; PTH123 is waived because this is the single
        # audited entry point for user files.
        handle = open(to_os_path(path), "rb")  # noqa: SIM115, PTH123
    except PermissionError as exc:
        raise FileLockedError("file is locked or access is denied", path=path) from exc
    with handle:
        yield handle


def is_temp_office_file(name: str) -> bool:
    """Return True for Office lock and temporary files that must not be indexed.

    Matches ``~$*`` (Word/Excel owner files), ``.~lock.*#`` (LibreOffice locks) and
    ``*.tmp``, ignoring case.
    """
    lowered = name.casefold()
    return any(fnmatch.fnmatchcase(lowered, pattern) for pattern in _TEMP_OFFICE_PATTERNS)
