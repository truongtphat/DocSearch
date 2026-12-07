"""The program Windows opens a file type with (M9-T13, D-074).

This is the only module that asks Windows for a file association. The query is injected, so tests
never touch the registry. Off Windows there is no association and the answer is ``None``.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

AssocQuery = Callable[[str], str | None]

ASSOCF_NONE = 0
ASSOCSTR_EXECUTABLE = 2
E_POINTER = 0x80004003
INITIAL_BUFFER_CHARS = 260


def default_program(extension: str, *, query: AssocQuery | None = None) -> Path | None:
    """The program Windows opens files of ``extension`` (e.g. ".pdf") with, or None.

    ``None`` means no program is registered for the extension, the program file is missing, or
    the system is not Windows.
    """
    ask = _query_executable if query is None else query
    raw = ask(extension)
    if not raw:
        return None
    candidate = Path(raw.strip().strip('"'))
    return candidate if candidate.is_file() else None


def _query_executable(extension: str) -> str | None:
    """The executable path from the Windows association, or None (never on other systems)."""
    if sys.platform != "win32":
        return None
    return _query_win32(extension)


def _query_win32(extension: str) -> str | None:  # pragma: no cover - needs Windows
    """Call ``AssocQueryStringW`` for the executable; grow the buffer once if it is too small."""
    function = ctypes.WinDLL("shlwapi").AssocQueryStringW
    function.argtypes = [
        wintypes.DWORD,
        ctypes.c_int,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    function.restype = ctypes.c_long
    size = wintypes.DWORD(INITIAL_BUFFER_CHARS)
    buffer = ctypes.create_unicode_buffer(INITIAL_BUFFER_CHARS)
    result = _call_assoc(function, extension, buffer, size)
    if result == E_POINTER:
        buffer = ctypes.create_unicode_buffer(size.value)
        result = _call_assoc(function, extension, buffer, size)
    if result != 0 or not buffer.value:
        return None
    return str(buffer.value)


def _call_assoc(
    function: Callable[..., int],
    extension: str,
    buffer: ctypes.Array[ctypes.c_wchar],
    size: wintypes.DWORD,
) -> int:  # pragma: no cover - needs Windows
    """One call; the HRESULT is returned as an unsigned number."""
    result = function(
        ASSOCF_NONE,
        ASSOCSTR_EXECUTABLE,
        extension,
        None,
        buffer,
        ctypes.byref(size),
    )
    return int(result) & 0xFFFFFFFF
