"""Shared helpers of the view models that read or write the index in the background (M5-T07).

``Runner`` is the one way a view model hands work to a worker thread (the app passes the
thread-pool runner from ``gui/workers.py``). ``run_now`` is the default: it runs at once on the
calling thread, which is what the tests use. No PySide6 import here.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

from docsearch.common.errors import DocSearchError

_LOG = logging.getLogger(__name__)


class Runner(Protocol):
    """Runs ``work`` (possibly on another thread), then calls ``done`` with its result."""

    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Run ``work`` and deliver its result to ``done``."""
        ...


def run_now[T](work: Callable[[], T], done: Callable[[T], None]) -> None:
    """The default runner: work and delivery happen at once, on this thread."""
    done(work())


def guarded[T](action: Callable[[], T]) -> T | None:
    """Run ``action``; a ``DocSearchError`` is logged by class name and gives ``None``.

    Only the class name is logged, never a message, a path or a query.
    """
    try:
        return action()
    except DocSearchError as exc:
        _LOG.warning("background index work failed: %s", type(exc).__name__)
        return None
