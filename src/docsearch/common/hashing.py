"""Content hashing with BLAKE2b-256. Files are streamed so large files stay out of memory."""

from __future__ import annotations

import hashlib
from pathlib import Path

from docsearch.common.fs import open_readonly

HASH_CHUNK = 1 << 20
_DIGEST_SIZE = 32


def hash_bytes(data: bytes) -> str:
    """Return the hex BLAKE2b-256 digest of ``data``."""
    return hashlib.blake2b(data, digest_size=_DIGEST_SIZE).hexdigest()


def hash_file(path: Path, *, chunk_size: int = HASH_CHUNK) -> str:
    """Return the hex BLAKE2b-256 digest of a file, read in ``chunk_size`` pieces."""
    digest = hashlib.blake2b(digest_size=_DIGEST_SIZE)
    with open_readonly(path) as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
