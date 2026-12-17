"""Starts, watches and stops the indexer process from the desktop app (M5-T01). No Qt.

The indexer is a normal child process (``docsearch index --daemon``), not a fork. The two
processes share only the index database: the app reads the daemon's state from the ``control``
table and asks it to stop by writing ``daemon = stop`` there. No sockets.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from typing import Protocol

from docsearch.common.paths import cli_program, is_frozen
from docsearch.common.subprocess_flags import NO_WINDOW
from docsearch.services.daemon import DaemonState

log = logging.getLogger("docsearch.gui.indexer")

DAEMON_ARGS: tuple[str, ...] = ("index", "--daemon")
STOP_WAIT_SECONDS = 10.0
POLL_SECONDS = 0.1


class ProcessHandle(Protocol):
    """The part of ``subprocess.Popen`` the app uses."""

    def poll(self) -> int | None:
        """Exit code, or ``None`` while the process runs."""
        ...

    def terminate(self) -> None:
        """Ask the process to end at once."""
        ...


class IndexerControl(Protocol):
    """What the view models need from the indexer: start it and stop it (M5-T08)."""

    def start(self) -> None:
        """Start the indexer unless it runs."""
        ...

    def stop(self) -> None:
        """Stop the indexer."""
        ...


def _nothing() -> None:
    """Default for the optional hooks."""


def indexer_command(args: Sequence[str]) -> list[str]:
    """The command line of the indexer with ``args``.

    From source: ``python -m docsearch <args>``. In a packaged build ``sys.executable`` is the
    GUI program, so the command is the CLI program next to it (M6-T09).
    """
    if is_frozen():
        return [str(cli_program()), *args]
    return [sys.executable, "-m", "docsearch", *args]


def launch_daemon(args: Sequence[str]) -> subprocess.Popen[bytes]:
    """Start the indexer (see :func:`indexer_command`) without a console window or any pipes.

    The indexer writes its own errors to the log file; the start itself is logged here (M10-T07).
    """
    command = indexer_command(args)
    log.info("starting indexer: %s", subprocess.list2cmdline(command))
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
    except OSError:
        log.error("indexer could not be started", exc_info=True)
        raise
    log.info("indexer started: process %d", process.pid)
    return process


class IndexerProcess:
    """Owns at most one indexer process started by this app instance.

    ``launcher`` starts the process, ``state`` reads the daemon state from the index,
    ``stop`` writes the stop request, ``reset`` clears an old stop request before a start,
    ``wake`` asks an idle daemon to start a pass now (M5-T07).
    ``clock`` and ``sleep`` exist so tests need no real waiting.
    """

    def __init__(
        self,
        launcher: Callable[[Sequence[str]], ProcessHandle],
        state: Callable[[], DaemonState],
        stop: Callable[[], None],
        reset: Callable[[], None] = _nothing,
        wake: Callable[[], None] = _nothing,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._launcher = launcher
        self._state = state
        self._stop = stop
        self._reset = reset
        self._wake = wake
        self._clock = clock
        self._sleep = sleep
        self._handle: ProcessHandle | None = None

    def daemon_state(self) -> DaemonState:
        """The daemon state as the index reports it now."""
        return self._state()

    def is_running(self) -> bool:
        """True while the process this app started has not exited."""
        handle = self._handle
        if handle is None:
            return False
        code = handle.poll()
        if code is None:
            return True
        if code != 0:
            log.warning("indexer process ended with exit code %d", code)
        self._handle = None
        return False

    def update_now(self) -> None:
        """Start a pass now: starts the indexer when it is stopped, else wakes an idle one."""
        if self._state() is DaemonState.STOPPED:
            self.start()
        else:
            self._wake()

    def start(self) -> None:
        """Start the indexer unless one already runs (ours, or one the index reports as alive)."""
        if self.is_running() or self._state() is not DaemonState.STOPPED:
            return
        self._reset()
        self._handle = self._launcher(DAEMON_ARGS)

    def stop(self) -> None:
        """Request a stop, wait up to ten seconds for our process to exit, then terminate it."""
        self._stop()
        handle = self._handle
        if handle is None:
            return
        if not self._wait_for_exit(handle, STOP_WAIT_SECONDS):
            handle.terminate()
        if handle.poll() is not None:
            self._handle = None

    def _wait_for_exit(self, handle: ProcessHandle, seconds: float) -> bool:
        deadline = self._clock() + seconds
        while handle.poll() is None:
            if self._clock() >= deadline:
                return False
            self._sleep(POLL_SECONDS)
        return True
