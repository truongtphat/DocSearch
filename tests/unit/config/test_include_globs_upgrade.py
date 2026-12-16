"""Tests for upgrading the pre-M13-T06 default include_globs list."""

from __future__ import annotations

from pathlib import Path

from docsearch.common.paths import CONFIG_FILE_NAME
from docsearch.config.loader import PREVIOUS_DEFAULT_GLOBS, load_settings
from docsearch.config.settings import Settings


def test_previous_default_include_globs_upgrades_to_include_xml(tmp_path: Path) -> None:
    config = tmp_path / CONFIG_FILE_NAME
    globs_toml = ", ".join(f'"{glob}"' for glob in PREVIOUS_DEFAULT_GLOBS)
    config.write_text(f"include_globs = [{globs_toml}]\n", encoding="utf-8")

    loaded = load_settings(config)

    assert "*.xml" in Settings().include_globs
    assert loaded.include_globs == Settings().include_globs


def test_previous_default_include_globs_in_any_order_upgrades(tmp_path: Path) -> None:
    config = tmp_path / CONFIG_FILE_NAME
    reordered = ", ".join(f'"{glob}"' for glob in reversed(PREVIOUS_DEFAULT_GLOBS))
    config.write_text(f"include_globs = [{reordered}]\n", encoding="utf-8")

    assert load_settings(config).include_globs == Settings().include_globs


def test_custom_include_globs_is_preserved(tmp_path: Path) -> None:
    config = tmp_path / CONFIG_FILE_NAME
    config.write_text('include_globs = ["*.pdf", "*.docx"]\n', encoding="utf-8")

    assert load_settings(config).include_globs == ("*.pdf", "*.docx")


def test_custom_list_with_extra_glob_is_preserved(tmp_path: Path) -> None:
    config = tmp_path / CONFIG_FILE_NAME
    config.write_text(
        'include_globs = ["*.pdf", "*.docx", "*.doc", "*.xlsx", "*.txt"]\n',
        encoding="utf-8",
    )

    assert load_settings(config).include_globs == (
        "*.pdf",
        "*.docx",
        "*.doc",
        "*.xlsx",
        "*.txt",
    )
