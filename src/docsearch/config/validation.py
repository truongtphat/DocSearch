"""Value checks of ``config.toml`` (M-config split): ranges, choices and cross-field rules.

Every check raises ``ConfigError`` whose message starts with the dotted key name. No file I/O.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypeGuard

from docsearch.common.errors import ConfigError
from docsearch.config.settings import (
    KNOWN_LANGUAGES,
    AgentSettings,
    ConfidenceSettings,
    Settings,
    is_clock_time,
)
from docsearch.domain.enums import OcrMode

_TESSDATA_MODELS: frozenset[str] = frozenset({"fast", "best"})
_UI_LANGUAGES: frozenset[str] = frozenset({"vi", "en"})
_THEMES: frozenset[str] = frozenset({"system", "light", "dark"})
_WORKERS_RANGE: tuple[int, int] = (1, 32)
_DPI_RANGE: tuple[int, int] = (150, 600)
_AUTO_PAUSE_CPU_RANGE: tuple[int, int] = (10, 100)
_LOG_KEEP_DAYS: frozenset[int] = frozenset({30, 90, 120})


def is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _fail(key: str, what: str, path: Path | None) -> ConfigError:
    return ConfigError(f"{key}: {what}", path=path)


def _check_int_range(key: str, value: object, bounds: tuple[int, int], path: Path | None) -> None:
    low, high = bounds
    if not is_int(value):
        raise _fail(key, f"must be an integer from {low} to {high}", path)
    if not low <= value <= high:
        raise _fail(key, f"must be an integer from {low} to {high}", path)


def _check_choice(key: str, value: object, allowed: frozenset[str], path: Path | None) -> None:
    if not isinstance(value, str) or value not in allowed:
        choices = ", ".join(repr(item) for item in sorted(allowed))
        raise _fail(key, f"must be one of {choices}", path)


def _check_languages(languages: tuple[str, ...], path: Path | None) -> None:
    if not languages:
        raise _fail("languages", "must not be empty", path)
    for code in languages:
        if code not in KNOWN_LANGUAGES:
            raise _fail("languages", f"unsupported language {code!r}", path)


def _check_ocr_mode(value: str, path: Path | None) -> None:
    try:
        OcrMode(value)
    except ValueError as exc:
        choices = ", ".join(repr(mode.value) for mode in OcrMode)
        raise _fail("ocr_mode", f"must be one of {choices}", path) from exc


def _check_clock_time(key: str, value: object, path: Path | None) -> None:
    if not isinstance(value, str) or not is_clock_time(value):
        raise _fail(key, "must be a time written HH:MM, for example 02:00", path)


def validate_fields(settings: Settings, path: Path | None) -> None:
    _check_int_range("workers", settings.workers, _WORKERS_RANGE, path)
    _check_int_range("ocr_dpi", settings.ocr_dpi, _DPI_RANGE, path)
    _check_choice("tessdata_model", settings.tessdata_model, _TESSDATA_MODELS, path)
    _check_languages(settings.languages, path)
    _check_choice("ui_language", settings.ui_language, _UI_LANGUAGES, path)
    _check_choice("theme", settings.theme, _THEMES, path)
    _check_ocr_mode(settings.ocr_mode, path)
    _check_clock_time("nightly_time", settings.nightly_time, path)
    _check_int_range(
        "auto_pause_cpu_percent", settings.auto_pause_cpu_percent, _AUTO_PAUSE_CPU_RANGE, path
    )
    if not is_int(settings.log_keep_days) or settings.log_keep_days not in _LOG_KEEP_DAYS:
        raise _fail("log_keep_days", "must be 30, 90 or 120", path)
    classify = settings.classify
    if not is_int(classify.min_text_chars) or classify.min_text_chars < 1:
        raise _fail("classify.min_text_chars", "must be an integer of at least 1", path)
    coverage = classify.mixed_image_coverage
    if not is_number(coverage) or not 0 < coverage <= 1:
        raise _fail("classify.mixed_image_coverage", "must be greater than 0 and at most 1", path)
    _check_confidence(settings.confidence, path)
    _check_agents(settings.agents, path)


def _check_agents(agents: AgentSettings, path: Path | None) -> None:
    if not is_int(agents.warning_version) or agents.warning_version < 0:
        raise _fail("agents.warning_version", "must be an integer of at least 0", path)


def _check_confidence(confidence: ConfidenceSettings, path: Path | None) -> None:
    """Thresholds on the 0-100 scale with ``0 <= fair_min < good_min <= 100``."""
    for name, value in (("good_min", confidence.good_min), ("fair_min", confidence.fair_min)):
        if not is_number(value) or not 0 <= value <= 100:
            raise _fail(f"confidence.{name}", "must be a number from 0 to 100", path)
    if not confidence.fair_min < confidence.good_min:
        raise _fail("confidence.good_min", "must be greater than confidence.fair_min", path)
