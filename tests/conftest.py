"""Pytest configuration: blocks real network access for the whole test session.

Loopback addresses stay allowed because Windows ``socketpair`` and ``multiprocessing``
use them. Any other host raises :class:`NetworkBlockedError`.
"""

from __future__ import annotations

import socket
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from tests._guards import LOOPBACK, NETWORK_FORBIDDEN_MESSAGE, NetworkBlockedError

_IP_FAMILIES = frozenset({socket.AF_INET, socket.AF_INET6})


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
