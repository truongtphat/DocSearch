"""Tests for the grabs and the waits of the screenshot tool (M14-T20), without a real window."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtGui import QColor, QImage

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_capture  # noqa: E402 - the harness lives in ../scripts, not in an importable package
from shot_app import _application  # noqa: E402 - the harness lives in ../scripts

from docsearch.gui.viewmodels.preview_vm import PreviewViewModel  # noqa: E402 - after sys.path

pytestmark = pytest.mark.gui


@dataclass
class FakePreview:
    """The few fields of the preview view model that the wait reads."""

    busy: bool = False
    preparing: bool = False
    current: object | None = None
    error: str | None = None


def test_is_blank_is_false_for_a_picture_with_two_colours() -> None:
    image = QImage(4, 4, QImage.Format.Format_ARGB32)
    image.fill(QColor(10, 10, 10))
    image.setPixelColor(2, 2, QColor(250, 250, 250))
    assert shot_capture.is_blank(image) is False


def test_wait_for_preview_reports_the_error_of_a_failed_preview() -> None:
    preview = FakePreview(error="catalog.key")
    app = _application(False)
    reason = shot_capture._wait_for_preview(app, cast(PreviewViewModel, preview), 0.5)
    assert reason == "catalog.key"


def test_wait_for_preview_times_out_while_the_preview_is_busy() -> None:
    preview = FakePreview(busy=True)
    app = _application(False)
    reason = shot_capture._wait_for_preview(app, cast(PreviewViewModel, preview), 0.05)
    assert reason == "timeout after 0.05 s"


def test_wait_for_preview_returns_none_when_a_unit_is_shown() -> None:
    preview = FakePreview(current=object())
    app = _application(False)
    assert shot_capture._wait_for_preview(app, cast(PreviewViewModel, preview), 0.5) is None
