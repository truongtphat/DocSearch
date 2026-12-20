"""Folder pane settings (M14-T09): display names, pane state and card sizes round-trip; old files
still load; invalid name entries are ignored."""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

import pytest

from docsearch.common.errors import ConfigError
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.render import render_settings
from docsearch.config.settings import Settings

NAMES = (("D:\\Papers\\Work", "Office"), ("E:/Archive", "Old papers"))


def _round_trip(settings: Settings, tmp_path: Path) -> Settings:
    target = tmp_path / "config.toml"
    write_settings(settings, target)
    return load_settings(target)


def test_defaults_are_empty_and_undecided() -> None:
    settings = Settings()
    assert settings.folder_names == ()
    assert settings.folder_pane_open is None
    assert settings.cards_sizes == ()


def test_folder_names_round_trip_with_backslashes_and_vietnamese(tmp_path: Path) -> None:
    loaded = _round_trip(replace(Settings(), folder_names=NAMES), tmp_path)
    assert loaded.folder_names == NAMES


def test_pane_state_and_card_sizes_round_trip(tmp_path: Path) -> None:
    settings = replace(Settings(), folder_pane_open=False, cards_sizes=(0, 220, 560, 680))
    loaded = _round_trip(settings, tmp_path)
    assert loaded.folder_pane_open is False
    assert loaded.cards_sizes == (0, 220, 560, 680)


def test_open_pane_round_trips_as_true(tmp_path: Path) -> None:
    assert (
        _round_trip(replace(Settings(), folder_pane_open=True), tmp_path).folder_pane_open is True
    )


def test_undecided_pane_state_is_not_written() -> None:
    text = render_settings(Settings())
    assert "folder_pane_open" not in text
    assert "cards_sizes" not in text
    assert "[folder_names]" not in text


def test_old_file_without_the_new_keys_loads_with_defaults(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    target.write_text("workers = 3\nadvanced_open = true\n", encoding="utf-8")
    loaded = load_settings(target)
    assert loaded.workers == 3
    assert loaded.advanced_open is True
    assert loaded.folder_names == ()
    assert loaded.folder_pane_open is None


def test_folder_names_table_is_read(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    target.write_text('[folder_names]\n"D:/Papers" = "Office"\n', encoding="utf-8")
    assert load_settings(target).folder_names == (("D:/Papers", "Office"),)


def test_a_name_that_is_not_text_is_ignored_and_logged_by_key(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    target = tmp_path / "config.toml"
    target.write_text('[folder_names]\n"D:/Papers" = 12\n"E:/Box" = "Box"\n', encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="docsearch.config"):
        loaded = load_settings(target)
    assert loaded.folder_names == (("E:/Box", "Box"),)
    assert "folder_names.D:/Papers" in caplog.text


def test_folder_names_that_is_not_a_table_is_an_error(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    target.write_text('folder_names = ["x"]\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="folder_names"):
        load_settings(target)


def test_cards_sizes_must_be_whole_numbers(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    target.write_text('cards_sizes = ["wide"]\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="cards_sizes"):
        load_settings(target)


def test_folder_pane_open_must_be_true_or_false(tmp_path: Path) -> None:
    target = tmp_path / "config.toml"
    target.write_text('folder_pane_open = "yes"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="folder_pane_open"):
        load_settings(target)
