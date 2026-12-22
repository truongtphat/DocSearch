"""Render ``Settings`` as ``config.toml`` text (M-config split). Pure: no file I/O.

``ensure_ascii`` stays off in the JSON string writer, so Vietnamese text is written as is.
"""

from __future__ import annotations

import json
from collections.abc import Iterable

from docsearch.config.settings import DEFAULT_HOTKEY, Settings
from docsearch.domain.enums import OcrMode


def _quote(text: str) -> str:
    """TOML basic string. JSON escapes are valid TOML; ``ensure_ascii`` must stay off."""
    return json.dumps(text, ensure_ascii=False)


def _str_array(items: Iterable[str]) -> str:
    return "[" + ", ".join(_quote(item) for item in items) + "]"


def _int_array(items: Iterable[int]) -> str:
    return "[" + ", ".join(str(item) for item in items) + "]"


def _folder_name_lines(names: Iterable[tuple[str, str]]) -> list[str]:
    """The ``[folder_names]`` table; a table with no entries is not written at all."""
    rows = [f"{_quote(folder)} = {_quote(name)}" for folder, name in names]
    return ["", "[folder_names]", *rows] if rows else []


def render_settings(settings: Settings) -> str:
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
        f"theme = {_quote(settings.theme)}",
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
    if settings.folder_pane_open is not None:
        lines.append(f"folder_pane_open = {'true' if settings.folder_pane_open else 'false'}")
    if settings.cards_sizes:
        lines.append(f"cards_sizes = {_int_array(settings.cards_sizes)}")
    if settings.hotkey != DEFAULT_HOTKEY:
        lines.append(f"hotkey = {_quote(settings.hotkey)}")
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
    lines += _folder_name_lines(settings.folder_names)
    return "\n".join(lines) + "\n"
