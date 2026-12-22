"""The result of applying the settings and the change set it is based on (M5-T08). No Qt."""

from __future__ import annotations

from dataclasses import dataclass, fields

from docsearch.config.settings import Settings


@dataclass(frozen=True, slots=True)
class ApplyOutcome:
    """What ``apply`` did. ``error`` is a catalog key; ``None`` when nothing failed."""

    changed: tuple[str, ...] = ()
    restarted: bool = False
    error: str | None = None


def changed_fields(old: Settings, new: Settings) -> tuple[str, ...]:
    """Names of the ``Settings`` fields whose values differ, in declaration order."""
    return tuple(
        field.name
        for field in fields(Settings)
        if getattr(old, field.name) != getattr(new, field.name)
    )
