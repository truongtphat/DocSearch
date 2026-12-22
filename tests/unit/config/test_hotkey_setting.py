"""The global shortcut setting (M14-T12): it round-trips, an absent key or a bad value gives the
default, and an empty text means no shortcut."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings


def _load_text(tmp_path: Path, body: str) -> Settings:
    target = tmp_path / "config.toml"
    target.write_text(body, encoding="utf-8")
    return load_settings(target)


def test_the_default_shortcut_is_ctrl_alt_f() -> None:
    assert Settings().hotkey == "Ctrl+Alt+F"


def test_a_changed_shortcut_round_trips(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(replace(Settings(), hotkey="Ctrl+Shift+F5"), target)

    assert load_settings(target).hotkey == "Ctrl+Shift+F5"


def test_an_empty_shortcut_means_none_and_round_trips(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(replace(Settings(), hotkey=""), target)

    assert load_settings(target).hotkey == ""


def test_an_absent_key_gives_the_default(tmp_path: Path) -> None:
    assert _load_text(tmp_path, "workers = 2\n").hotkey == "Ctrl+Alt+F"


def test_text_that_is_not_a_usable_shortcut_falls_back_to_the_default(tmp_path: Path) -> None:
    assert _load_text(tmp_path, 'hotkey = "Shift+F"\n').hotkey == "Ctrl+Alt+F"


def test_a_value_of_the_wrong_type_falls_back_to_the_default(tmp_path: Path) -> None:
    assert _load_text(tmp_path, "hotkey = 7\n").hotkey == "Ctrl+Alt+F"


def test_a_valid_but_not_normalised_shortcut_is_loaded_normalised(tmp_path: Path) -> None:
    assert _load_text(tmp_path, 'hotkey = "win+q"\n').hotkey == "Win+Q"
    assert _load_text(tmp_path, 'hotkey = "ctrl + alt + f"\n').hotkey == "Ctrl+Alt+F"


def test_the_default_shortcut_is_not_written_so_an_old_file_keeps_its_keys(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    write_settings(Settings(), target)

    assert "hotkey" not in target.read_text(encoding="utf-8")
