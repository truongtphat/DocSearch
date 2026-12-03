"""Tests for BLAKE2b content hashing."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

from docsearch.common.hashing import hash_bytes, hash_file


def test_hash_empty_file(tmp_path: Path) -> None:
    empty = tmp_path / "empty.bin"
    empty.write_bytes(b"")
    assert hash_file(empty) == hashlib.blake2b(b"", digest_size=32).hexdigest()


def test_hash_file_equals_hash_bytes(tmp_path: Path) -> None:
    data = random.Random(20260101).randbytes(3 * 1024 * 1024)
    target = tmp_path / "big.bin"
    target.write_bytes(data)
    assert hash_file(target) == hash_bytes(data)


def test_small_chunk_same_result(tmp_path: Path) -> None:
    data = random.Random(7).randbytes(1000)
    target = tmp_path / "small.bin"
    target.write_bytes(data)
    assert hash_file(target, chunk_size=7) == hash_bytes(data)


def test_hash_bytes_is_blake2b_256() -> None:
    assert hash_bytes(b"abc") == hashlib.blake2b(b"abc", digest_size=32).hexdigest()
    assert len(hash_bytes(b"abc")) == 64
