"""Pytest configuration: blocks real network access for the whole test session.

Loopback addresses stay allowed because Windows ``socketpair`` and ``multiprocessing``
use them. Any other host raises :class:`NetworkBlockedError`.
"""

from __future__ import annotations

import multiprocessing
import os
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Any

import pytest

from docsearch.common.logging import close_logging
from docsearch.common.paths import ENV_DATA_DIR
from tests._guards import LOOPBACK, NETWORK_FORBIDDEN_MESSAGE, NetworkBlockedError

_IP_FAMILIES = frozenset({socket.AF_INET, socket.AF_INET6})

# How long a test may take to let its background threads and child processes finish.
LEFTOVER_GRACE_SECONDS = 2.0

# Threads that may outlive a test, matched by exact name. Keep this empty: a leftover thread
# is a leak that must be stopped by the test or fixed in the product code.
LONG_LIVED_THREAD_NAMES: frozenset[str] = frozenset()


def _check_host(host: object) -> None:
    """Allow loopback and unspecified hosts; refuse anything else."""
    if host is None or host == "":
        return
    if not isinstance(host, str) or host not in LOOPBACK:
        raise NetworkBlockedError(NETWORK_FORBIDDEN_MESSAGE)


def _check_address(family: int, address: object) -> None:
    """Check an IP socket address; local (non-IP) families are never blocked."""
    if family not in _IP_FAMILIES:
        return
    if isinstance(address, tuple) and address:
        _check_host(address[0])
    else:
        raise NetworkBlockedError(NETWORK_FORBIDDEN_MESSAGE)


def _guard_socket_method(original: Callable[..., Any]) -> Callable[..., Any]:
    def guarded(self: socket.socket, address: object) -> Any:
        _check_address(self.family, address)
        return original(self, address)

    return guarded


def _guard_create_connection(original: Callable[..., Any]) -> Callable[..., Any]:
    def guarded(address: tuple[object, ...], *args: Any, **kwargs: Any) -> Any:
        _check_address(socket.AF_INET, address)
        return original(address, *args, **kwargs)

    return guarded


def _guard_getaddrinfo(original: Callable[..., Any]) -> Callable[..., Any]:
    def guarded(host: object, *args: Any, **kwargs: Any) -> Any:
        _check_host(host)
        return original(host, *args, **kwargs)

    return guarded


def _leftover_threads(before: frozenset[threading.Thread], deadline: float) -> list[str]:
    """Names of threads started during the test that are still alive at the deadline."""
    names: list[str] = []
    current = threading.current_thread()
    for thread in threading.enumerate():
        if thread in before or thread is current or thread.name in LONG_LIVED_THREAD_NAMES:
            continue
        if isinstance(thread, threading._DummyThread):
            # A native thread that called into Python (a C library callback). Python cannot
            # join it or see it end, so it is not a leak this guard can judge.
            continue
        thread.join(max(0.0, deadline - time.monotonic()))
        if thread.is_alive():
            names.append(f"thread {thread.name}")
    return names


def _leftover_processes(before: frozenset[BaseProcess], deadline: float) -> list[str]:
    """Names of child processes started during the test that are still alive at the deadline."""
    names: list[str] = []
    for child in multiprocessing.active_children():
        if child in before:
            continue
        child.join(max(0.0, deadline - time.monotonic()))
        if child.is_alive():
            names.append(f"process {child.name}")
    return names


def _leftovers_from(
    threads_before: frozenset[threading.Thread],
    processes_before: frozenset[BaseProcess],
) -> list[str]:
    deadline = time.monotonic() + LEFTOVER_GRACE_SECONDS
    names: list[str] = _leftover_threads(threads_before, deadline)
    names.extend(_leftover_processes(processes_before, deadline))
    return names


def _wait_for_qt_pool(grace_ms: int) -> list[str]:
    """Wait for the Qt global thread pool to finish its queued work; name it when it does not.

    The GUI view models hand work to ``QThreadPool.globalInstance()``. Those workers are native
    threads that Python's ``threading`` cannot see, so a task queued by one test could run
    during a later test and write to that test's data folder. Only checked when PySide6 is
    already loaded, so the non-GUI suite never imports Qt.
    """
    qt_core = sys.modules.get("PySide6.QtCore")
    if qt_core is None:
        return []
    finished: bool = qt_core.QThreadPool.globalInstance().waitForDone(grace_ms)
    return [] if finished else ["Qt global thread pool"]


def _describe(names: Iterable[str]) -> str:
    return ", ".join(sorted(names))


@pytest.fixture(autouse=True)
def _no_stray_background_work() -> Iterator[None]:
    """Fail a test that leaves background work running (it would leak into the next test).

    Checked: threads and child processes started during the test, and the Qt worker pool. A
    stray worker writes to the data folder of whichever test runs while it is alive (the flaky
    ``index.db`` re-created after a delete). Work that ends within the grace period is fine.
    This fixture is set up first and torn down last, so the test's own data folder is still
    in place while leftover work is waited for.
    """
    threads_before = frozenset(threading.enumerate())
    processes_before = frozenset(multiprocessing.active_children())
    yield
    leftovers = _wait_for_qt_pool(int(LEFTOVER_GRACE_SECONDS * 1000))
    leftovers.extend(_leftovers_from(threads_before, processes_before))
    if leftovers:
        pytest.fail(f"background work left running: {_describe(leftovers)}")


@pytest.fixture(autouse=True)
def _private_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep every test out of the real app data folder, and close the log file after it.

    The CLI and the desktop app always log to the app data folder (M10-T07). A test that sets
    its own ``DOCSEARCH_DATA_DIR`` overrides this one. The log handler is closed afterwards so
    no test keeps a file of another test's folder open. Error hooks set by an entry point are
    restored.
    """
    if ENV_DATA_DIR not in os.environ:
        monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "app-data-default"))
    # Entry points install error hooks (log_uncaught_errors); undo them after the test.
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    yield
    close_logging()


@pytest.fixture(autouse=True)
def _block_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Patch the socket entry points used for outgoing connections and name lookups."""
    monkeypatch.setattr(socket.socket, "connect", _guard_socket_method(socket.socket.connect))
    monkeypatch.setattr(socket.socket, "connect_ex", _guard_socket_method(socket.socket.connect_ex))
    monkeypatch.setattr(
        socket, "create_connection", _guard_create_connection(socket.create_connection)
    )
    monkeypatch.setattr(socket, "getaddrinfo", _guard_getaddrinfo(socket.getaddrinfo))
    yield
