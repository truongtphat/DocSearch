"""Archive domain objects: one listed member and the limits applied before extraction."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    """One entry of an archive listing, as stored in the archive."""

    name: str  # decoded, NFC, "/"-separated as stored in the archive
    size: int  # uncompressed bytes (0 for folders)
    packed_size: int  # compressed bytes (0 when unknown)
    is_dir: bool
    is_link: bool
    encrypted: bool


@dataclass(frozen=True, slots=True)
class ArchiveLimits:
    """Limits checked before anything is written (D-073)."""

    max_members: int = 20_000
    max_total_bytes: int = 4 * 1024**3
    max_ratio: float = 200.0  # total uncompressed / archive file size
    max_depth: int = 3  # nested archives, used by the service (M9-T08)
    free_space_margin: float = 0.10
