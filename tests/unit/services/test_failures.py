"""Tests for the exception-to-FailureReason mapping (M1-T07)."""

from __future__ import annotations

import errno

import pytest

from docsearch.common.errors import (
    CorruptFileError,
    EncryptedFileError,
    FileLockedError,
    UnsupportedFileError,
)
from docsearch.domain.enums import FailureReason
from docsearch.services.failures import failure_reason_for

_WINERROR = "winerror"


def _os_error(cls: type[OSError], code: int, winerror: int | None = None) -> OSError:
    """Build an OS error; ``winerror`` is set by attribute because it only exists on Windows."""
    exc = cls(code, "fake OS error")
    if winerror is not None:
        setattr(exc, _WINERROR, winerror)
    return exc


def test_encrypted_file_maps_to_encrypted() -> None:
    assert failure_reason_for(EncryptedFileError("locked by password")) is FailureReason.ENCRYPTED


def test_corrupt_file_maps_to_corrupt() -> None:
    assert failure_reason_for(CorruptFileError("damaged")) is FailureReason.CORRUPT


def test_unsupported_file_maps_to_unsupported() -> None:
    assert failure_reason_for(UnsupportedFileError("no extractor")) is FailureReason.UNSUPPORTED


def test_file_locked_error_maps_to_locked() -> None:
    assert failure_reason_for(FileLockedError("in use")) is FailureReason.LOCKED


@pytest.mark.parametrize("winerror", [32, 33])
def test_sharing_violation_permission_error_maps_to_locked(winerror: int) -> None:
    exc = _os_error(PermissionError, errno.EACCES, winerror=winerror)
    assert failure_reason_for(exc) is FailureReason.LOCKED


def test_os_error_with_sharing_winerror_maps_to_locked() -> None:
    assert failure_reason_for(_os_error(OSError, errno.EIO, winerror=32)) is FailureReason.LOCKED


def test_plain_permission_error_maps_to_permission_denied() -> None:
    exc = _os_error(PermissionError, errno.EACCES)
    assert failure_reason_for(exc) is FailureReason.PERMISSION_DENIED


def test_winerror_206_maps_to_path_too_long() -> None:
    assert (
        failure_reason_for(_os_error(OSError, errno.EINVAL, winerror=206))
        is FailureReason.PATH_TOO_LONG
    )


def test_enametoolong_maps_to_path_too_long() -> None:
    exc = _os_error(OSError, errno.ENAMETOOLONG)
    assert failure_reason_for(exc) is FailureReason.PATH_TOO_LONG


def test_timeout_error_maps_to_timeout() -> None:
    assert failure_reason_for(TimeoutError("took too long")) is FailureReason.TIMEOUT


def test_missing_file_maps_to_internal_error() -> None:
    exc = _os_error(FileNotFoundError, errno.ENOENT)
    assert failure_reason_for(exc) is FailureReason.INTERNAL_ERROR


def test_unknown_exception_maps_to_internal_error() -> None:
    assert failure_reason_for(ValueError("unexpected")) is FailureReason.INTERNAL_ERROR
