"""Mapping of extraction errors to FailureReason codes (M9-T08, D-073).

One function, used at the service boundary: each failed archive is recorded with the code this
returns. Messages are never returned, only codes.
"""

from __future__ import annotations

import errno

from docsearch.common.errors import (
    ArchiveCorruptError,
    ArchiveEncryptedError,
    ArchiveError,
    ArchiveTargetExistsError,
    ArchiveTimeoutError,
    ArchiveTooLargeError,
    ArchiveToolMissingError,
    ArchiveUnsafePathError,
    DiskFullError,
    FileLockedError,
)
from docsearch.domain.enums import FailureReason
from docsearch.scanning.walker import classify_os_error

_REASON_BY_ERROR: tuple[tuple[type[BaseException], FailureReason], ...] = (
    (ArchiveEncryptedError, FailureReason.ARCHIVE_ENCRYPTED),
    (ArchiveCorruptError, FailureReason.ARCHIVE_CORRUPT),
    (ArchiveUnsafePathError, FailureReason.ARCHIVE_UNSAFE_PATH),
    (ArchiveTooLargeError, FailureReason.ARCHIVE_TOO_LARGE),
    (ArchiveToolMissingError, FailureReason.ARCHIVE_TOOL_MISSING),
    (ArchiveTargetExistsError, FailureReason.TARGET_EXISTS),
    (DiskFullError, FailureReason.DISK_FULL),
    (ArchiveTimeoutError, FailureReason.TIMEOUT),
    (FileLockedError, FailureReason.LOCKED),
    (ArchiveError, FailureReason.ARCHIVE_CORRUPT),
)


def failure_reason(exc: BaseException) -> FailureReason:
    """The FailureReason code for an error raised while extracting one archive.

    Unknown errors map to ``INTERNAL_ERROR``. Messages are never returned, only codes.
    """
    for error_type, reason in _REASON_BY_ERROR:
        if isinstance(exc, error_type):
            return reason
    if isinstance(exc, OSError):
        if exc.errno == errno.ENOSPC:
            return FailureReason.DISK_FULL
        return classify_os_error(exc)
    return FailureReason.INTERNAL_ERROR
