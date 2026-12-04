"""Shared test helper: Windows byte-range locks on generated files (M3-T12).

A lock held by one handle makes reads through another handle fail with ``PermissionError``,
which the sniffer maps to ``FailureReason.LOCKED``. Only Windows enforces these locks.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def byte_range_lock(path: Path) -> Iterator[None]:
    """Hold a Windows byte-range lock over the whole file until the block ends."""
    import msvcrt  # noqa: PLC0415 - Windows only, so not importable at module level on other OS

    size = path.stat().st_size
    handle = open(path, "rb")  # noqa: SIM115, PTH123 - the test owns this handle
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, size)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, size)
    finally:
        handle.close()


def lock_enforced(path: Path) -> bool:
    """True when a second handle cannot read the locked file."""
    try:
        with open(path, "rb") as probe:  # noqa: PTH123 - read-only probe
            probe.read(1)
    except PermissionError:
        return True
    return False
