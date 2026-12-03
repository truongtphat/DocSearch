"""Shared guard definitions used by the test suite (conftest and test_bans)."""

from __future__ import annotations

LOOPBACK: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})
NETWORK_FORBIDDEN_MESSAGE = "network access is forbidden in DocSearch tests"


class NetworkBlockedError(RuntimeError):
    """Raised when a test tries to open a non-loopback network connection."""
