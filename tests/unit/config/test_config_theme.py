"""The ``theme`` setting of ``config.toml`` (M14-T03): default, checks, round trip, old files."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.loader import default_settings, load_settings, write_settings
from docsearch.config.settings import Settings


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_default_theme_is_system() -> None:
    assert Settings().theme == "system"
    assert default_settings().theme == "system"


def test_file_with_theme_dark_loads(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", 'theme = "dark"\n')
    assert load_settings(path).theme == "dark"


@pytest.mark.parametrize("value", ["system", "light", "dark"])
def test_every_allowed_theme_loads(tmp_path: Path, value: str) -> None:
    path = _write(tmp_path / "config.toml", f'theme = "{value}"\n')
    assert load_settings(path).theme == value


def test_unknown_theme_is_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", 'theme = "blue"\n')
    with pytest.raises(ConfigError, match=r"^theme: must be one of"):
        load_settings(path)


def test_non_string_theme_is_rejected(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", "theme = 1\n")
    with pytest.raises(ConfigError, match=r"^theme:"):
        load_settings(path)


def test_write_rejects_unknown_theme(tmp_path: Path) -> None:
    settings = dataclasses.replace(default_settings(), theme="blue")
    with pytest.raises(ConfigError, match=r"^theme:"):
        write_settings(settings, tmp_path / "config.toml")


def test_theme_round_trips_through_the_writer(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    settings = dataclasses.replace(default_settings(), theme="dark")
    write_settings(settings, path)
    assert 'theme = "dark"' in path.read_text(encoding="utf-8")
    assert load_settings(path).theme == "dark"


def test_old_config_without_the_key_loads_as_system(tmp_path: Path) -> None:
    path = _write(tmp_path / "config.toml", 'ui_language = "en"\nworkers = 3\n')
    settings = load_settings(path)
    assert settings.theme == "system"
    assert settings.ui_language == "en"
    assert settings.workers == 3
