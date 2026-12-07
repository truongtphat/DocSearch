"""Fictional archives for tests (stdlib only, dev-only, never packaged).

Every name and sentence here is invented. The helpers write ZIP files that exercise the
archive safety rules: legacy names, unsafe members, encryption flags, truncation, bombs
and nesting.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Mapping
from pathlib import Path

SAMPLE_TEXT = "Hợp đồng mẫu số 01 - công ty giả định\n".encode()
BOMB_BLOCK = b"\x00" * (1 << 20)
_LOCAL_SIGNATURE = b"PK\x03\x04"
_CENTRAL_SIGNATURE = b"PK\x01\x02"
_FLAGS_OFFSET_LOCAL = 6
_FLAGS_OFFSET_CENTRAL = 8
_ENCRYPTED_FLAG = 0x1


class _RawNameZipInfo(zipfile.ZipInfo):
    """A ZipInfo whose stored name bytes are given directly (no UTF-8 flag).

    ``zipfile`` only exposes UTF-8 or ASCII names; legacy code pages need the raw bytes.
    The override is private API of CPython 3.12 (``_encodeFilenameFlags``); it is used only
    by this test helper.
    """

    raw_name: bytes = b""

    def _encodeFilenameFlags(self) -> tuple[bytes, int]:  # noqa: N802 - CPython name
        return self.raw_name, self.flag_bits


def _raw_info(name: str, encoding: str) -> _RawNameZipInfo:
    info = _RawNameZipInfo(name)
    info.raw_name = name.encode(encoding)
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def write_zip(
    path: Path,
    files: Mapping[str, bytes],
    *,
    utf8_names: bool = True,
    legacy_encoding: str | None = None,
) -> Path:
    """Write a ZIP with the given members.

    With ``utf8_names`` (default) names are stored as UTF-8 (the flag is set for non-ASCII
    names). Otherwise, or when ``legacy_encoding`` is given, names are stored in that code
    page (default cp1258) without the UTF-8 flag.
    """
    encoding = legacy_encoding or "cp1258"
    use_raw = legacy_encoding is not None or not utf8_names
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            if use_raw:
                zf.writestr(_raw_info(name, encoding), data)
            else:
                zf.writestr(name, data)
    return path


def write_legacy_vietnamese_zip(path: Path) -> Path:
    """A ZIP whose names are cp1258 bytes without the UTF-8 flag (old Windows tools).

    Names are limited to characters cp1258 can store precomposed.
    """
    return write_zip(
        path,
        {
            "Hóa đơn tháng 01.txt": SAMPLE_TEXT,
            "Hóa đơn tháng 02.txt": SAMPLE_TEXT,
        },
        legacy_encoding="cp1258",
    )


def write_unsafe_zip(path: Path, member_name: str) -> Path:
    """A ZIP with one member under a raw name such as ``../evil.txt`` or ``C:/x.txt``."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(zipfile.ZipInfo(member_name), b"not extracted")
    return path


def write_encrypted_like_zip(path: Path) -> Path:
    """A ZIP whose members carry the encryption flag (bit 0).

    ``zipfile`` cannot encrypt, so the flag bytes of the local and central headers are set
    after writing. The content is not encrypted; readers only see the flag.
    """
    write_zip(path, {"secret.txt": SAMPLE_TEXT})
    data = bytearray(path.read_bytes())
    for signature, offset in (
        (_LOCAL_SIGNATURE, _FLAGS_OFFSET_LOCAL),
        (_CENTRAL_SIGNATURE, _FLAGS_OFFSET_CENTRAL),
    ):
        start = data.find(signature)
        while start != -1:
            data[start + offset] |= _ENCRYPTED_FLAG
            start = data.find(signature, start + 1)
    path.write_bytes(bytes(data))
    return path


def write_bomb_zip(path: Path, size: int = 50 * 1024**2) -> Path:
    """A ZIP with one deflated member of ``size`` zero bytes (compression ratio far above 200)."""
    with (
        zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf,
        zf.open("zeros.bin", "w", force_zip64=True) as sink,
    ):
        remaining = size
        while remaining > 0:
            chunk = BOMB_BLOCK[: min(remaining, len(BOMB_BLOCK))]
            sink.write(chunk)
            remaining -= len(chunk)
    return path


def write_truncated_zip(path: Path) -> Path:
    """A valid ZIP cut in half (the central directory is lost)."""
    buffer = io.BytesIO()
    write_zip_bytes(buffer, {"note.txt": SAMPLE_TEXT, "more.txt": SAMPLE_TEXT * 20})
    whole = buffer.getvalue()
    path.write_bytes(whole[: len(whole) // 2])
    return path


def write_zip_bytes(buffer: io.BytesIO, files: Mapping[str, bytes]) -> None:
    """Write a ZIP with UTF-8 names into an in-memory buffer."""
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)


def write_nested_zip(path: Path, depth: int) -> Path:
    """A ZIP that holds ``inner.zip``, which holds another, ``depth`` levels down.

    The innermost archive holds ``note.txt``. Extract a level, then open ``inner.zip``
    from the extracted folder to reach the next level.
    """
    buffer = io.BytesIO()
    write_zip_bytes(buffer, {"note.txt": SAMPLE_TEXT})
    for _ in range(depth):
        outer = io.BytesIO()
        write_zip_bytes(outer, {"inner.zip": buffer.getvalue()})
        buffer = outer
    path.write_bytes(buffer.getvalue())
    return path
