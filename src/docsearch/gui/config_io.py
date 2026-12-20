"""Reads and writes the settings file for the desktop app (M5-T01): the saver and loader closures
the view models get, and the flag savers of the search tab. Every call reads or writes the file it
is given (default: the app config file); nothing is kept between calls.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from docsearch.common.paths import config_path
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings


def config_saver(config_file: Path | None) -> Callable[[Settings], None]:
    """Writes settings to ``config_file`` (default: the app config file) via the config layer."""

    def save(settings: Settings) -> None:
        write_settings(settings, config_file if config_file is not None else config_path())

    return save


def _value_saver[T](
    config_file: Path | None, update: Callable[[Settings, T], Settings]
) -> Callable[[T], None]:
    """Stores one setting, changed by ``update``; every other setting is kept."""
    load = config_loader(config_file)
    save = config_saver(config_file)

    def remember(value: T) -> None:
        save(update(load(), value))

    return remember


def _flag_saver(
    config_file: Path | None, update: Callable[[Settings, bool], Settings]
) -> Callable[[bool], None]:
    """Stores one boolean setting, changed by ``update``; every other setting is kept."""
    return _value_saver(config_file, update)


def group_preference_saver(config_file: Path | None) -> Callable[[bool], None]:
    """Stores the "Group by file" choice of the search tab; every other setting is kept."""
    return _flag_saver(config_file, lambda settings, value: replace(settings, group_by_file=value))


def advanced_panel_saver(config_file: Path | None) -> Callable[[bool], None]:
    """Stores whether the search tab's Advanced panel is open (M11-T14); nothing else."""
    return _flag_saver(config_file, lambda settings, value: replace(settings, advanced_open=value))


def folder_pane_saver(config_file: Path | None) -> Callable[[bool], None]:
    """Stores whether the search tab's folder pane is open (M14-T09); nothing else."""
    return _flag_saver(
        config_file, lambda settings, value: replace(settings, folder_pane_open=value)
    )


def folder_names_saver(
    config_file: Path | None,
) -> Callable[[tuple[tuple[str, str], ...]], None]:
    """Stores the display names of the watched folders (M14-T09); nothing else."""
    return _value_saver(config_file, lambda settings, names: replace(settings, folder_names=names))


def cards_sizes_saver(config_file: Path | None) -> Callable[[tuple[int, ...]], None]:
    """Stores the widths of the search tab's cards (M14-T09); nothing else."""
    return _value_saver(config_file, lambda settings, sizes: replace(settings, cards_sizes=sizes))


def config_loader(config_file: Path | None) -> Callable[[], Settings]:
    """Reads the settings from ``config_file`` (default: the app config file) on each call."""

    def load() -> Settings:
        return load_settings(config_file)

    return load
