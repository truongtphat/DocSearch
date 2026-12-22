"""The app starts in the language saved in the settings (M14-T18)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.container import build_gui_container
from tests.gui.wizard_support import StartLog


@pytest.mark.parametrize("code", ["vi", "en"])
def test_the_saved_language_is_shown_at_the_start(qtbot: QtBot, tmp_path: Path, code: str) -> None:
    gui = build_gui_container(
        Settings(ui_language=code), config_file=tmp_path / "config.toml", indexer=StartLog()
    )

    assert gui.catalog.language == code
