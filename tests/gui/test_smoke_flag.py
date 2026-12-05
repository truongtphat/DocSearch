"""The hidden ``--smoke`` flag of the desktop app (M6-T09): build the main window, then exit 0.

The autouse fixture in ``conftest.py`` gives every test its own app-data folder, so the smoke run
never touches a real index or config file.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from docsearch.gui.app import (
    EXIT_CONFIG,
    EXIT_OK,
    SMOKE_FLAG,
    TRAY_FLAG,
    main,
    run_smoke,
    start_hidden,
)


def test_smoke_builds_the_main_window_and_returns_ok() -> None:
    assert run_smoke(None) == EXIT_OK


def test_smoke_flag_on_the_command_line_runs_the_smoke_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["DocSearch.exe", SMOKE_FLAG])

    assert main() == EXIT_OK


def test_smoke_with_an_unreadable_config_returns_the_config_code(tmp_path: Path) -> None:
    broken = tmp_path / "config.toml"
    broken.write_text("this is = = not toml\n", encoding="utf-8")

    assert run_smoke(broken) == EXIT_CONFIG


def test_tray_flag_hides_the_window_only_when_a_tray_exists() -> None:
    assert start_hidden([TRAY_FLAG], True) is True
    assert start_hidden([TRAY_FLAG], False) is False
    assert start_hidden([], True) is False
