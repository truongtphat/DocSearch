"""Tests for the dialog helpers of the screenshot tool (M14-T20): folders and screen lists."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_base  # noqa: E402 - the harness lives in ../scripts, not in an importable package
import shot_dialogs  # noqa: E402 - the harness lives in ../scripts, not in an importable package


def test_fictional_folder_is_made_once_under_the_work_folder(tmp_path: Path) -> None:
    folder = shot_dialogs._fictional_folder(tmp_path, "Documents")
    assert folder == tmp_path / "wizard" / "Documents"
    assert folder.is_dir()
    assert shot_dialogs._fictional_folder(tmp_path, "Documents") == folder


def test_settings_sections_are_the_five_tabs_in_order() -> None:
    assert shot_base.SETTINGS_SECTIONS == ("general", "folders", "scans", "agents", "it")
    assert shot_base.WIZARD_SCREENS == ("wizard-language", "wizard-folders", "wizard-start")
