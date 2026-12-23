"""A lock that only one process can hold: a locked byte of a file (Windows only).

Windows drops the lock when the process ends, however it ends, so a crash or a kill never leaves
it behind. The file stays; it is empty and only its lock counts. On other systems every process
gets the lock.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

RETRY_SECONDS = 0.2


class InstanceLock:
    """The lock of ``path``. ``wait_seconds`` is how long :meth:`acquire` waits for its turn."""

    def __init__(
        self, path: Path, wait_seconds: float, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        self._path = path
        self._wait_seconds = wait_seconds
        self._sleep = sleep
        self._handle: int | None = None

    def acquire(self) -> bool:
        """Take the lock; False when another process still holds it after the wait."""
        handle = os.open(self._path, os.O_RDWR | os.O_CREAT)
        deadline = time.monotonic() + self._wait_seconds
        while not _try_lock(handle):
            if time.monotonic() >= deadline:
                os.close(handle)
                return False
            self._sleep(RETRY_SECONDS)
        self._handle = handle
        return True

    def release(self) -> None:
        """Give the lock back; nothing happens when it is not held."""
        if self._handle is not None:
            os.close(self._handle)  # closing the file drops its lock
            self._handle = None


def _try_lock(handle: int) -> bool:
    if sys.platform != "win32":
        return True
    import msvcrt  # noqa: PLC0415 - exists on Windows only

    try:
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
    except OSError:  # another process holds it
        return False
    return True
