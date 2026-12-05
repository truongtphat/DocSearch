"""Settings model: one immutable object for everything the user can configure.

Every field has a default, so ``Settings()`` is a valid configuration. Loading, writing and
validation live in :mod:`docsearch.config.loader`. Build a changed copy with
``dataclasses.replace``; never mutate a settings object.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docsearch.domain.enums import OcrMode

# Replaced by the language-pack registry in M2-T03 (architecture section 8).
KNOWN_LANGUAGES: frozenset[str] = frozenset({"vi", "en"})


@dataclass(frozen=True, slots=True)
class ClassifySettings:
    """Thresholds for classifying PDF pages as text, scanned or mixed (used by M1-T05)."""

    # Visible non-space characters a page needs to count as "has text".
    min_text_chars: int = 25
    # Image area / page area from which a text page is MIXED.
    mixed_image_coverage: float = 0.30


@dataclass(frozen=True, slots=True)
class ConfidenceSettings:
    """Mean OCR word confidence (0-100) thresholds for the good / fair / blurry buckets.

    A page at or above ``good_min`` is good; at or above ``fair_min`` is fair; below is blurry.
    Valid when ``0 <= fair_min < good_min <= 100``. The values are provisional until the
    OCR accuracy set B (M3-T05) confirms them.
    """

    good_min: float = 85.0
    fair_min: float = 65.0


@dataclass(frozen=True, slots=True)
class Settings:
    """Every user-configurable value."""

    roots: tuple[Path, ...] = ()
    include_globs: tuple[str, ...] = ("*.pdf", "*.docx", "*.doc")
    exclude_globs: tuple[str, ...] = ()
    excluded_folders: tuple[str, ...] = ("$RECYCLE.BIN", "System Volume Information")
    workers: int = 2
    ocr_mode: OcrMode = OcrMode.INDEX_ONLY
    ocr_dpi: int = 300
    tessdata_model: str = "fast"  # "fast" | "best"
    languages: tuple[str, ...] = ("vi", "en")
    ui_language: str = "vi"
    notifications: bool = True  # desktop notifications; read by the notifier (M5-T09)
    # Index new and changed files once when the indexer starts (M6-T01); read at each start.
    startup_check: bool = True
    # Watch the source folders while the indexer runs and check changed ones (M6-T02).
    watch_folders: bool = True
    data_dir: Path | None = None  # None = app_data_dir()
    classify: ClassifySettings = field(default_factory=ClassifySettings)
    confidence: ConfidenceSettings = field(default_factory=ConfidenceSettings)
