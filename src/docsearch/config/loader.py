"""Load, validate and write ``config.toml``.

A missing file means defaults; loading never creates files. Writing is atomic (temp file
then ``os.replace``). Unknown keys are logged by key name only, never by value.
"""

from __future__ import annotations

import logging
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch.common.errors import ConfigError
from docsearch.common.paths import config_path
from docsearch.config.hotkey_setting import read_hotkey
from docsearch.config.render import render_settings
from docsearch.config.settings import (
    AgentSettings,
    ClassifySettings,
    ConfidenceSettings,
    Settings,
)
from docsearch.config.validation import is_int, is_number, validate_fields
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
        "theme",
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
        "folder_names",
        "folder_pane_open",
        "cards_sizes",
        "hotkey",
    }
)
_CLASSIFY_KEYS: frozenset[str] = frozenset({"min_text_chars", "mixed_image_coverage"})
# The include list before M13-T06 added XML (D-085). A stored list with exactly these items
# (in any order) is read as the current default, so existing users get e-invoices without
# editing their config. Any other list is the user's own choice and is kept as it is.
PREVIOUS_DEFAULT_GLOBS: tuple[str, ...] = ("*.pdf", "*.docx", "*.doc", "*.xlsx")
_CONFIDENCE_KEYS: frozenset[str] = frozenset({"good_min", "fair_min"})
_AGENTS_KEYS: frozenset[str] = frozenset({"enabled", "warning_version"})


def default_settings() -> Settings:
    """Return the built-in settings."""
    return Settings()


def load_settings(path: Path | None = None) -> Settings:
    """Load settings from ``path`` (default: ``config_path()``); a missing file gives defaults."""
    target = config_path() if path is None else path
    if not target.is_file():
        return default_settings()
    settings = _parse(_read_table(target), target)
    validate_fields(settings, target)
    return settings


def validate_settings(settings: Settings) -> None:
    """Raise ``ConfigError`` (message starts with the dotted key name) for an invalid value."""
    validate_fields(settings, None)


def write_settings(settings: Settings, path: Path) -> None:
    """Validate and atomically write ``settings`` as UTF-8 TOML, creating parent folders."""
    validate_settings(settings)
    text = render_settings(settings)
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
        if not is_int(value):
            raise self.fail(name, "expected an integer")
        return value

    def get_float(self, name: str, default: float) -> float:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not is_number(value):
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

    def get_optional_bool(self, name: str) -> bool | None:
        """A true/false value, or ``None`` when the key is absent (the value is not decided)."""
        if name not in self.raw:
            return None
        return self.get_bool(name, False)

    def get_ints(self, name: str, default: tuple[int, ...]) -> tuple[int, ...]:
        if name not in self.raw:
            return default
        value = self.raw[name]
        if not isinstance(value, list) or not all(is_int(item) for item in value):
            raise self.fail(name, "expected a list of whole numbers")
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


def _folder_names(raw: Mapping[str, Any], path: Path) -> tuple[tuple[str, str], ...]:
    """The ``[folder_names]`` table as (path text, name) pairs. An entry whose name is not text
    is ignored and logged by its key only (M14-T09); a non-table section is an error."""
    section = raw.get("folder_names", {})
    if not isinstance(section, Mapping):
        raise ConfigError("folder_names: expected a table", path=path)
    pairs: list[tuple[str, str]] = []
    for folder, name in section.items():
        if isinstance(name, str):
            pairs.append((folder, name))
        else:
            _LOG.warning("folder name ignored, not a string: folder_names.%s", folder)
    return tuple(pairs)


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
        theme=top.get_str("theme", defaults.theme),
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
        folder_names=_folder_names(raw, path),
        folder_pane_open=top.get_optional_bool("folder_pane_open"),
        cards_sizes=top.get_ints("cards_sizes", defaults.cards_sizes),
        hotkey=read_hotkey(raw, defaults.hotkey),
    )
