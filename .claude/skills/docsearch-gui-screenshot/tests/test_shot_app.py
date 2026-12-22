"""Tests for the Qt application, the theme and the quiet logs of the screenshot tool (M14-T20)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_app  # noqa: E402 - the harness lives in ../scripts, not in an importable package

from docsearch.config.settings import Settings  # noqa: E402 - the harness lives in ../scripts
from docsearch.gui.theme import LIGHT_TOKENS, set_active_tokens  # noqa: E402

pytestmark = pytest.mark.gui


def test_quiet_library_logs_silences_the_docsearch_logger() -> None:
    logger = logging.getLogger("docsearch")
    before = logger.level
    try:
        shot_app._quiet_library_logs()
        assert logger.level == logging.CRITICAL
    finally:
        logger.setLevel(before)


def test_application_is_the_one_qt_application() -> None:
    assert shot_app._application(False) is shot_app._application(False)


def test_apply_app_theme_follows_the_theme_setting(tmp_path: Path) -> None:
    app = shot_app._application(False)
    sheet = app.styleSheet()
    settings = Settings(roots=(tmp_path,), ui_language="en", theme="dark")
    controller = shot_app.apply_app_theme(app, settings)
    try:
        assert controller.current == "dark"
    finally:
        controller.deleteLater()
        set_active_tokens(LIGHT_TOKENS)
        app.setStyleSheet(sheet)
