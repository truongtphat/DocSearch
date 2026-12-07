"""A minimal RAR 5.0 writer for tests (stdlib only, dev-only, never packaged; M9-T07).

Written from the public RAR 5.0 archive format description: signature, then blocks. Each block
is a CRC32 (uint32 little-endian, over everything after it), a header size (vint), a header type
(vint), header flags (vint), an optional data-area size (vint) and type-specific fields. Only
stored files (method 0) are written, so the data area holds the file bytes unchanged.

The fixture is verified by 7-Zip in the ``sevenzip`` tests; ``parse_rar5_blocks`` checks the
structure without a tool.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

RAR5_SIGNATURE = b"Rar!\x1a\x07\x01\x00"
BLOCK_MAIN = 1
BLOCK_FILE = 2
BLOCK_END = 5
FLAG_DATA_AREA = 0x0002
FILE_FLAG_CRC = 0x0004
FILE_ATTRIBUTES_ARCHIVE = 0x20
HOST_WINDOWS = 0
METHOD_STORED = 0
_VINT_PAYLOAD = 0x7F
_VINT_MORE = 0x80


def vint(value: int) -> bytes:
    """Variable-length integer: 7 bits per byte, least significant group first."""
    if value < 0:
        raise ValueError("vint values are not negative")
    out = bytearray()
    while True:
        group = value & _VINT_PAYLOAD
        value >>= 7
        if value:
            out.append(group | _VINT_MORE)
        else:
            out.append(group)
            return bytes(out)


def _block(block_type: int, body: bytes, data_size: int | None = None) -> bytes:
    """One header: CRC32, header size, type, flags, optional data-area size, then ``body``.

    The caller appends the data area itself when ``data_size`` is given.
    """
    flags = 0 if data_size is None else FLAG_DATA_AREA
    rest = vint(block_type) + vint(flags)
    if data_size is not None:
        rest += vint(data_size)
    rest += body
    covered = vint(len(rest)) + rest
    return struct.pack("<I", zlib.crc32(covered) & 0xFFFFFFFF) + covered


def _file_block(name: str, data: bytes) -> bytes:
    name_bytes = name.encode("utf-8")
    body = (
        vint(FILE_FLAG_CRC)
        + vint(len(data))
        + vint(FILE_ATTRIBUTES_ARCHIVE)
        + struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF)
        + vint(METHOD_STORED)  # compression information: version 0, method 0 (stored)
        + vint(HOST_WINDOWS)
        + vint(len(name_bytes))
        + name_bytes
    )
    return _block(BLOCK_FILE, body, data_size=len(data)) + data


def rar5_bytes(files: Mapping[str, bytes]) -> bytes:
    """The whole archive as bytes: signature, main header, one stored file per entry, end."""
    main = _block(BLOCK_MAIN, vint(0))  # archive flags: single volume, not solid
    members = b"".join(_file_block(name, data) for name, data in files.items())
    end = _block(BLOCK_END, vint(0))  # end-of-archive flags: no next volume
    return RAR5_SIGNATURE + main + members + end


def write_rar5_stored(path: Path, files: Mapping[str, bytes]) -> Path:
    """Write a RAR 5.0 archive with the given files stored (no compression) and return ``path``."""
    path.write_bytes(rar5_bytes(files))
    return path


@dataclass(frozen=True, slots=True)
class Rar5Block:
    """One parsed block: its type, its flags and where its data area starts and ends."""

    block_type: int
    flags: int
    data_size: int
    body: bytes


def _read_vint(buffer: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        byte = buffer[offset]
        offset += 1
        value |= (byte & _VINT_PAYLOAD) << shift
        shift += 7
        if not byte & _VINT_MORE:
            return value, offset


def parse_rar5_blocks(archive: bytes) -> list[Rar5Block]:
    """Parse the blocks after the signature and check every CRC32 (ValueError on a mismatch).

    Used by the tests to confirm the fixture's structure without running a tool.
    """
    if not archive.startswith(RAR5_SIGNATURE):
        raise ValueError("not a RAR 5.0 archive")
    offset = len(RAR5_SIGNATURE)
    blocks: list[Rar5Block] = []
    while offset < len(archive):
        (stored_crc,) = struct.unpack_from("<I", archive, offset)
        start = offset + 4
        size, body_start = _read_vint(archive, start)
        end = body_start + size
        if zlib.crc32(archive[start:end]) & 0xFFFFFFFF != stored_crc:
            raise ValueError("header CRC32 does not match")
        block_type, pos = _read_vint(archive, body_start)
        flags, pos = _read_vint(archive, pos)
        data_size = 0
        if flags & FLAG_DATA_AREA:
            data_size, pos = _read_vint(archive, pos)
        blocks.append(Rar5Block(block_type, flags, data_size, archive[pos:end]))
        offset = end + data_size
    return blocks
