"""Tells an OCR worker that the process which started it is gone.

The indexer can end without stopping its workers: it is killed when a stop takes too long, or it
crashes. A worker left behind would go on reading pages for nobody and keep the index file open.
"""

from __future__ import annotations

import multiprocessing
import os
import threading
import time

EXIT_GRACE_SECONDS = 10.0
_EXIT_CODE = 1


class ParentWatch:
    """Waits for the parent process in a thread; ``gone`` is true once it has ended.

    The worker then has ``EXIT_GRACE_SECONDS`` to finish its page, which removes the temporary
    page image, and to leave its loop. After that the process is ended where it stands.
    """

    def __init__(self) -> None:
        self._gone = threading.Event()

    @property
    def gone(self) -> bool:
        """True once the parent has ended."""
        return self._gone.is_set()

    def start(self) -> None:
        """Start watching; does nothing outside a ``multiprocessing`` child."""
        if multiprocessing.parent_process() is not None:
            threading.Thread(target=self._watch, name="parent-watch", daemon=True).start()

    def _watch(self) -> None:
        parent = multiprocessing.parent_process()
        if parent is None:
            return
        parent.join()
        self._gone.set()
        time.sleep(EXIT_GRACE_SECONDS)
        os._exit(_EXIT_CODE)
