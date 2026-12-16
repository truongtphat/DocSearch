"""Load, validate and write ``config.toml``.

A missing file means defaults; loading never creates files. Writing is atomic (temp file
then ``os.replace``). Unknown keys are logged by key name only, never by value.
"""

from __future__ import annotations

import json
import logging
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard

from docsearch.common.errors import ConfigError
from docsearch.common.paths import config_path
from docsearch.config.settings import (
    KNOWN_LANGUAGES,
    AgentSettings,
    ClassifySettings,
    ConfidenceSettings,
    Settings,
    is_clock_time,
)
from docsearch.domain.enums import OcrMode

_LOG = logging.getLogger("docsearch.config")

_TOP_KEYS: frozenset[str] = frozenset(
    {
        "roots",
        "include_globs",
        "exclude_globs",
        "excluded_folders",
        "workers",
        "ocr_mode",
        "ocr_dpi",
        "tessdata_model",
        "languages",
        "ui_language",
        "notifications",
        "group_by_file",
        "advanced_open",
        "startup_check",
        "watch_folders",
        "nightly_enabled",
        "nightly_time",
        "auto_pause",
        "auto_pause_cpu_percent",
        "log_keep_days",
        "data_dir",
        "classify",
        "confidence",
        "agents",
    }
)
_CLASSIFY_KEYS: frozenset[str] = frozenset({"min_text_chars", "mixed_image_coverage"})
# The include list before M13-T06 added XML (D-085). A stored list with exactly these items
# (in any order) is read as the current default, so existing users get e-invoices without
# editing their config. Any other list is the user's own choice and is kept as it is.
PREVIOUS_DEFAULT_GLOBS: tuple[str, ...] = ("*.pdf", "*.docx", "*.doc", "*.xlsx")
_CONFIDENCE_KEYS: frozenset[str] = frozenset({"good_min", "fair_min"})
_AGENTS_KEYS: frozenset[str] = frozenset({"enabled", "warning_version"})
_TESSDATA_MODELS: frozenset[str] = frozenset({"fast", "best"})
_UI_LANGUAGES: frozenset[str] = frozenset({"vi", "en"})
_WORKERS_RANGE: tuple[int, int] = (1, 32)
_DPI_RANGE: tuple[int, int] = (150, 600)
_AUTO_PAUSE_CPU_RANGE: tuple[int, int] = (10, 100)
_LOG_KEEP_DAYS: frozenset[int] = frozenset({30, 90, 120})


def default_settings() -> Settings:
    """Return the built-in settings."""
    return Settings()


def load_settings(path: Path | None = None) -> Settings:
    """Load settings from ``path`` (default: ``config_path()``); a missing file gives defaults."""
    target = config_path() if path is None else path
    if not target.is_file():
        return default_settings()
    settings = _parse(_read_table(target), target)
    _validate(settings, target)
    return settings


def validate_settings(settings: Settings) -> None:
    """Raise ``ConfigError`` (message starts with the dotted key name) for an invalid value."""
    _validate(settings, None)


def write_settings(settings: Settings, path: Path) -> None:
    """Validate and atomically write ``settings`` as UTF-8 TOML, creating parent folders."""
    validate_settings(settings)
    text = _render(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise ConfigError("cannot write config file", path=path) from exc


# --- reading -----------------------------------------------------------------------------


def _read_table(path: Path) -> dict[str, Any]:
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError("cannot read config file", path=path) from exc
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML: {exc}", path=path) from exc


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class _Table:
    """One TOML table with typed getters that name the key in every error."""

    raw: Mapping[str, Any]
    prefix: str  # "" for the top level, "classify." for the [classify] table
    path: Path

    def fail(self, name: str, what: str) -> ConfigError:
        return ConfigError(f"{self.prefix}{name}: {what}", path=self.path)

    def get_int(self, name: str, default: int) -> int:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not _is_int(value):
            raise self.fail(name, "expected an integer")
        return value

    def get_float(self, name: str, default: float) -> float:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not _is_number(value):
            raise self.fail(name, "expected a number")
        return float(value)

    def get_bool(self, name: str, default: bool) -> bool:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not isinstance(value, bool):
            raise self.fail(name, "expected true or false")
        return value

    def get_str(self, name: str, default: str) -> str:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not isinstance(value, str):
            raise self.fail(name, "expected a string")
        return value

    def get_strs(self, name: str, default: tuple[str, ...]) -> tuple[str, ...]:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise self.fail(name, "expected a list of strings")
        return tuple(value)

    def get_paths(self, name: str, default: tuple[Path, ...]) -> tuple[Path, ...]:
        if name not in self.raw:
            return default
        return tuple(Path(item) for item in self.get_strs(name, ()))

    def get_optional_path(self, name: str) -> Path | None:
        if name not in self.raw:
            return None
        return Path(self.get_str(name, ""))

    def get_ocr_mode(self, name: str, default: OcrMode) -> OcrMode:
        raw_value = self.get_str(name, default.value)
        try:
            return OcrMode(raw_value)
        except ValueError as exc:
            choices = ", ".join(repr(mode.value) for mode in OcrMode)
            raise self.fail(name, f"must be one of {choices}") from exc

    def warn_unknown(self, known: frozenset[str]) -> None:
        for key in self.raw:
            if key not in known:
                _LOG.warning("unknown config key: %s%s", self.prefix, key)


def _section(raw: Mapping[str, Any], name: str, known: frozenset[str], path: Path) -> _Table:
    """The ``[name]`` table as a ``_Table``; a missing table is empty, a non-table is an error."""
    section_raw = raw.get(name, {})
    if not isinstance(section_raw, Mapping):
        raise ConfigError(f"{name}: expected a table", path=path)
    table = _Table(section_raw, f"{name}.", path)
    table.warn_unknown(known)
    return table


def _include_globs(stored: tuple[str, ...]) -> tuple[str, ...]:
    """The stored include list, or the current default when it is the previous default (M13-T06)."""
    if sorted(stored) == sorted(PREVIOUS_DEFAULT_GLOBS):
        return Settings().include_globs
    return stored


def _parse(raw: Mapping[str, Any], path: Path) -> Settings:
    top = _Table(raw, "", path)
    top.warn_unknown(_TOP_KEYS)
    classify_table = _section(raw, "classify", _CLASSIFY_KEYS, path)
    confidence_table = _section(raw, "confidence", _CONFIDENCE_KEYS, path)
    agents_table = _section(raw, "agents", _AGENTS_KEYS, path)
    defaults = Settings()
    default_classify = defaults.classify
    default_confidence = defaults.confidence
    default_agents = defaults.agents
    return Settings(
        roots=top.get_paths("roots", defaults.roots),
        include_globs=_include_globs(top.get_strs("include_globs", defaults.include_globs)),
        exclude_globs=top.get_strs("exclude_globs", defaults.exclude_globs),
        excluded_folders=top.get_strs("excluded_folders", defaults.excluded_folders),
        workers=top.get_int("workers", defaults.workers),
        ocr_mode=top.get_ocr_mode("ocr_mode", defaults.ocr_mode),
        ocr_dpi=top.get_int("ocr_dpi", defaults.ocr_dpi),
        tessdata_model=top.get_str("tessdata_model", defaults.tessdata_model),
        languages=top.get_strs("languages", defaults.languages),
        ui_language=top.get_str("ui_language", defaults.ui_language),
        notifications=top.get_bool("notifications", defaults.notifications),
        group_by_file=top.get_bool("group_by_file", defaults.group_by_file),
        advanced_open=top.get_bool("advanced_open", defaults.advanced_open),
        startup_check=top.get_bool("startup_check", defaults.startup_check),
        watch_folders=top.get_bool("watch_folders", defaults.watch_folders),
        nightly_enabled=top.get_bool("nightly_enabled", defaults.nightly_enabled),
        nightly_time=top.get_str("nightly_time", defaults.nightly_time),
        auto_pause=top.get_bool("auto_pause", defaults.auto_pause),
        auto_pause_cpu_percent=top.get_int(
            "auto_pause_cpu_percent", defaults.auto_pause_cpu_percent
        ),
        log_keep_days=top.get_int("log_keep_days", defaults.log_keep_days),
        data_dir=top.get_optional_path("data_dir"),
        classify=ClassifySettings(
            min_text_chars=classify_table.get_int(
                "min_text_chars", default_classify.min_text_chars
            ),
            mixed_image_coverage=classify_table.get_float(
                "mixed_image_coverage", default_classify.mixed_image_coverage
            ),
        ),
        confidence=ConfidenceSettings(
            good_min=confidence_table.get_float("good_min", default_confidence.good_min),
            fair_min=confidence_table.get_float("fair_min", default_confidence.fair_min),
        ),
        agents=AgentSettings(
            enabled=agents_table.get_bool("enabled", default_agents.enabled),
            warning_version=agents_table.get_int("warning_version", default_agents.warning_version),
        ),
    )


# --- validation --------------------------------------------------------------------------


def _fail(key: str, what: str, path: Path | None) -> ConfigError:
    return ConfigError(f"{key}: {what}", path=path)


def _check_int_range(key: str, value: object, bounds: tuple[int, int], path: Path | None) -> None:
    low, high = bounds
    if not _is_int(value):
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


def _validate(settings: Settings, path: Path | None) -> None:
    _check_int_range("workers", settings.workers, _WORKERS_RANGE, path)
    _check_int_range("ocr_dpi", settings.ocr_dpi, _DPI_RANGE, path)
    _check_choice("tessdata_model", settings.tessdata_model, _TESSDATA_MODELS, path)
    _check_languages(settings.languages, path)
    _check_choice("ui_language", settings.ui_language, _UI_LANGUAGES, path)
    _check_ocr_mode(settings.ocr_mode, path)
    _check_clock_time("nightly_time", settings.nightly_time, path)
    _check_int_range(
        "auto_pause_cpu_percent", settings.auto_pause_cpu_percent, _AUTO_PAUSE_CPU_RANGE, path
    )
    if not _is_int(settings.log_keep_days) or settings.log_keep_days not in _LOG_KEEP_DAYS:
        raise _fail("log_keep_days", "must be 30, 90 or 120", path)
    classify = settings.classify
    if not _is_int(classify.min_text_chars) or classify.min_text_chars < 1:
        raise _fail("classify.min_text_chars", "must be an integer of at least 1", path)
    coverage = classify.mixed_image_coverage
    if not _is_number(coverage) or not 0 < coverage <= 1:
        raise _fail("classify.mixed_image_coverage", "must be greater than 0 and at most 1", path)
    _check_confidence(settings.confidence, path)
    _check_agents(settings.agents, path)


def _check_agents(agents: AgentSettings, path: Path | None) -> None:
    if not _is_int(agents.warning_version) or agents.warning_version < 0:
        raise _fail("agents.warning_version", "must be an integer of at least 0", path)


def _check_confidence(confidence: ConfidenceSettings, path: Path | None) -> None:
    """Thresholds on the 0-100 scale with ``0 <= fair_min < good_min <= 100``."""
    for name, value in (("good_min", confidence.good_min), ("fair_min", confidence.fair_min)):
        if not _is_number(value) or not 0 <= value <= 100:
            raise _fail(f"confidence.{name}", "must be a number from 0 to 100", path)
    if not confidence.fair_min < confidence.good_min:
        raise _fail("confidence.good_min", "must be greater than confidence.fair_min", path)


# --- writing -----------------------------------------------------------------------------


def _quote(text: str) -> str:
    """TOML basic string. JSON escapes are valid TOML; ``ensure_ascii`` must stay off."""
    return json.dumps(text, ensure_ascii=False)


def _str_array(items: Iterable[str]) -> str:
    return "[" + ", ".join(_quote(item) for item in items) + "]"


def _render(settings: Settings) -> str:
    classify = settings.classify
    lines = [
        f"roots = {_str_array(root.as_posix() for root in settings.roots)}",
        f"include_globs = {_str_array(settings.include_globs)}",
        f"exclude_globs = {_str_array(settings.exclude_globs)}",
        f"excluded_folders = {_str_array(settings.excluded_folders)}",
        f"workers = {settings.workers}",
        f"ocr_mode = {_quote(OcrMode(settings.ocr_mode).value)}",
        f"ocr_dpi = {settings.ocr_dpi}",
        f"tessdata_model = {_quote(settings.tessdata_model)}",
        f"languages = {_str_array(settings.languages)}",
        f"ui_language = {_quote(settings.ui_language)}",
        f"notifications = {'true' if settings.notifications else 'false'}",
        f"group_by_file = {'true' if settings.group_by_file else 'false'}",
        f"advanced_open = {'true' if settings.advanced_open else 'false'}",
        f"startup_check = {'true' if settings.startup_check else 'false'}",
        f"watch_folders = {'true' if settings.watch_folders else 'false'}",
        f"nightly_enabled = {'true' if settings.nightly_enabled else 'false'}",
        f"nightly_time = {_quote(settings.nightly_time)}",
        f"auto_pause = {'true' if settings.auto_pause else 'false'}",
        f"auto_pause_cpu_percent = {settings.auto_pause_cpu_percent}",
        f"log_keep_days = {settings.log_keep_days}",
    ]
    if settings.data_dir is not None:
        lines.append(f"data_dir = {_quote(settings.data_dir.as_posix())}")
    lines += [
        "",
        "[classify]",
        f"min_text_chars = {classify.min_text_chars}",
        f"mixed_image_coverage = {float(classify.mixed_image_coverage)!r}",
        "",
        "[confidence]",
        f"good_min = {float(settings.confidence.good_min)!r}",
        f"fair_min = {float(settings.confidence.fair_min)!r}",
        "",
        "[agents]",
        f"enabled = {'true' if settings.agents.enabled else 'false'}",
        f"warning_version = {settings.agents.warning_version}",
    ]
    return "\n".join(lines) + "\n"
