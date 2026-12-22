"""The result of applying the settings and the change set it is based on (M5-T08). No Qt."""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

from docsearch.common.folder_match import FolderSet
from docsearch.config.settings import Settings


@dataclass(frozen=True, slots=True)
class ApplyOutcome:
    """What ``apply`` did. ``error`` is a catalog key; ``None`` when nothing failed.

    ``removed`` lists the watched folders this save takes out of the index (M14-T24); their
    result comes later, through the callback given to ``apply``.
    """

    changed: tuple[str, ...] = ()
    restarted: bool = False
    error: str | None = None
    removed: tuple[Path, ...] = ()


@dataclass(frozen=True, slots=True)
class RemovalOutcome:
    """What a folder removal did, delivered when it finished (M14-T24).

    ``failed`` means it did not finish now; the rest of it is done at the next index update.
    """

    folders: tuple[Path, ...] = ()
    files: int = 0
    failed: bool = False


def removed_folders(old: tuple[Path, ...], new: tuple[Path, ...]) -> tuple[Path, ...]:
    """The folders of ``old`` that ``new`` no longer watches, in ``old`` order."""
    kept = FolderSet(new)
    return tuple(folder for folder in old if not kept.has_same(folder))


def changed_fields(old: Settings, new: Settings) -> tuple[str, ...]:
    """Names of the ``Settings`` fields whose values differ, in declaration order."""
    return tuple(
        field.name
        for field in fields(Settings)
        if getattr(old, field.name) != getattr(new, field.name)
    )
