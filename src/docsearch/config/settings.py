"""Settings model: one immutable object for everything the user can configure.

Every field has a default, so ``Settings()`` is a valid configuration. Loading, writing and
validation live in :mod:`docsearch.config.loader`. Build a changed copy with
``dataclasses.replace``; never mutate a settings object.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docsearch.domain.archives import ArchiveLimits
from docsearch.domain.enums import OcrMode

# Replaced by the language-pack registry in M2-T03 (architecture section 8).
KNOWN_LANGUAGES: frozenset[str] = frozenset({"vi", "en"})
_ASCII_DIGITS: frozenset[str] = frozenset("0123456789")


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
class AgentSettings:
    """[agents] (M12, D-086). MCP stays off until the user accepts the cloud warning."""

    enabled: bool = False
    warning_version: int = 0  # the WARNING_VERSION the user accepted; 0 = never


def is_clock_time(text: str) -> bool:
    """True when ``text`` is a 24-hour time written ``HH:MM`` (for example ``02:00``)."""
    if len(text) != 5 or text[2] != ":":
        return False
    hours, minutes = text[:2], text[3:]
    if not (_ASCII_DIGITS.issuperset(hours) and _ASCII_DIGITS.issuperset(minutes)):
        return False
    return int(hours) <= 23 and int(minutes) <= 59


DEFAULT_HOTKEY = "Ctrl+Alt+F"  # the shortcut that shows the search window (M14-T12)


@dataclass(frozen=True, slots=True)
class Settings:
    """Every user-configurable value."""

    roots: tuple[Path, ...] = ()
    include_globs: tuple[str, ...] = ("*.pdf", "*.docx", "*.doc", "*.xlsx", "*.xml")
    exclude_globs: tuple[str, ...] = ()
    excluded_folders: tuple[str, ...] = ("$RECYCLE.BIN", "System Volume Information")
    workers: int = 2
    ocr_mode: OcrMode = OcrMode.INDEX_ONLY
    ocr_dpi: int = 300
    tessdata_model: str = "fast"  # "fast" | "best"
    languages: tuple[str, ...] = ("vi", "en")
    ui_language: str = "vi"
    # Colour theme (M14-T03): "system" follows Windows app mode, or "light" / "dark".
    theme: str = "system"
    notifications: bool = True  # desktop notifications; read by the notifier (M5-T09)
    # The app no longer uses this (M14-T25): it always groups results by file. The key stays so
    # that old config files load without a warning and other savers keep its value.
    group_by_file: bool = True
    # The search tab's Advanced panel was open (M11-T14); the tab saves a change of it here.
    advanced_open: bool = False
    # Index new and changed files once when the indexer starts (M6-T01); read at each start.
    startup_check: bool = True
    # Watch the source folders while the indexer runs and check changed ones (M6-T02).
    watch_folders: bool = True
    # Run a headless change check every night at ``nightly_time`` (HH:MM) via a per-user
    # scheduled task (M6-T03). The task is registered when the settings are saved.
    nightly_enabled: bool = False
    nightly_time: str = "02:00"
    # Pause the OCR workers on battery or when the CPU is busy with other work (M6-T04).
    # Read when the indexer starts. The CPU limit is a percentage from 10 to 100.
    auto_pause: bool = False
    auto_pause_cpu_percent: int = 70
    # Days the daily log files are kept: 30, 90 or 120 (M10-T07, D-077).
    log_keep_days: int = 90
    data_dir: Path | None = None  # None = app_data_dir()
    classify: ClassifySettings = field(default_factory=ClassifySettings)
    confidence: ConfidenceSettings = field(default_factory=ConfidenceSettings)
    # Limits for extracting archives (M9-T06, D-073). The config file cannot set them yet.
    archives: ArchiveLimits = field(default_factory=ArchiveLimits)
    # AI agent access through MCP (M12-T01, D-086). Off until the warning is accepted.
    agents: AgentSettings = field(default_factory=AgentSettings)
    # Display names of watched folders (M14-T09): (path text, name) pairs, set in the folder pane.
    folder_names: tuple[tuple[str, str], ...] = ()
    # The folder pane of the search tab was open (M14-T09); None = not decided yet (first start).
    folder_pane_open: bool | None = None
    # Widths of the search tab's cards, left to right, as the splitter had them (M14-T09).
    cards_sizes: tuple[int, ...] = ()
    # The global shortcut that shows the search window (M14-T12): "Ctrl+Alt+F" style text, or
    # "" for none. Changed in Settings (General) and applied at once.
    hotkey: str = DEFAULT_HOTKEY
