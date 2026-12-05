"""Windows DPAPI: protect and unprotect bytes for the current Windows user (M6-T07).

Only this module calls ``Crypt32``. The keys are bound to the user's Windows login, so a blob
written by one account cannot be read by another. Nothing in the default storage path calls
this module; it backs the encryption measurement and the optional index protection.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes

from docsearch.common.errors import DocSearchError

CRYPTPROTECT_UI_FORBIDDEN = 0x1
# Callable(encrypt, data) -> result. ``encrypt`` True protects, False unprotects.
DpapiCall = Callable[[bool, bytes], bytes]


class DpapiError(DocSearchError):
    """DPAPI could not protect or unprotect the data, or it is not available on this system."""


class _DataBlob(ctypes.Structure):
    """The Win32 ``DATA_BLOB`` structure."""

    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _crypt32_call(encrypt: bool, data: bytes) -> bytes:
    """Run ``CryptProtectData`` or ``CryptUnprotectData`` on ``data`` (current-user scope)."""
    if sys.platform != "win32":
        raise DpapiError("DPAPI is only available on Windows")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    source = ctypes.create_string_buffer(data, max(len(data), 1))
    in_blob = _DataBlob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DataBlob()
    function = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    ok = function(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        code = ctypes.get_last_error()
        operation = "protect" if encrypt else "unprotect"
        raise DpapiError(f"DPAPI {operation} failed (Windows error {code})")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


class Dpapi:
    """DPAPI operations with the Win32 call injected, so tests can fake it.

    The default call is :func:`_crypt32_call`. Errors from the call are raised unchanged.
    """

    def __init__(self, call: DpapiCall = _crypt32_call) -> None:
        self._call = call

    def protect(self, data: bytes) -> bytes:
        """Return a DPAPI blob that only the current Windows user can open."""
        return self._call(True, data)

    def unprotect(self, blob: bytes) -> bytes:
        """Return the bytes sealed in ``blob``.

        Raises:
            DpapiError: the blob was altered, belongs to another user, or is not a DPAPI blob.
        """
        return self._call(False, blob)


_DEFAULT = Dpapi()


def protect(data: bytes) -> bytes:
    """Protect ``data`` for the current Windows user (see :class:`Dpapi`)."""
    return _DEFAULT.protect(data)


def unprotect(blob: bytes) -> bytes:
    """Recover the data sealed by :func:`protect` (see :class:`Dpapi`)."""
    return _DEFAULT.unprotect(blob)
