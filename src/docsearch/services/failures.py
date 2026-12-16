"""Map any exception raised while reading a file to one stable ``FailureReason``.

This is the only mapping from exceptions to failure codes. Survey (M1-T07) and indexing
(M2) both call it at the service boundary. Generic OS error rules live in
``docsearch.scanning.walker.classify_os_error`` and are reused here, not copied.
"""

from __future__ import annotations

from docsearch.common.errors import (
    CorruptFileError,
    EInvoiceInvalidError,
    EncryptedFileError,
    FileLockedError,
    UnsupportedFileError,
    XmlUnsafeError,
)
from docsearch.domain.enums import FailureReason
from docsearch.scanning.walker import classify_os_error

# Checked in order: specific classes first. TimeoutError is an OSError subclass, so it must
# come before the generic OSError rules (which are delegated to classify_os_error).
_SPECIFIC_REASONS: tuple[tuple[type[BaseException], FailureReason], ...] = (
    (EncryptedFileError, FailureReason.ENCRYPTED),
    (CorruptFileError, FailureReason.CORRUPT),
    (UnsupportedFileError, FailureReason.UNSUPPORTED),
    (FileLockedError, FailureReason.LOCKED),
    (TimeoutError, FailureReason.TIMEOUT),
    (XmlUnsafeError, FailureReason.XML_UNSAFE),
    (EInvoiceInvalidError, FailureReason.EINVOICE_INVALID),
)


def failure_reason_for(exc: BaseException) -> FailureReason:
    """Return the failure code for ``exc``. Unknown errors map to ``INTERNAL_ERROR``."""
    for error_type, reason in _SPECIFIC_REASONS:
        if isinstance(exc, error_type):
            return reason
    if isinstance(exc, OSError):
        return classify_os_error(exc)
    return FailureReason.INTERNAL_ERROR
