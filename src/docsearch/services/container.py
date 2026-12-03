"""Composition root: builds the services that interfaces use, from ``Settings``.

Later tasks add services as fields and construct them in :func:`build_container`. Interfaces
receive a ``Container`` and never construct infrastructure themselves.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.config.settings import Settings


@dataclass(frozen=True, slots=True)
class Container:
    """Everything a command needs. Frozen: build a new container instead of mutating one."""

    settings: Settings


def build_container(settings: Settings) -> Container:
    """Create the container for the given settings. Does no I/O."""
    return Container(settings=settings)
