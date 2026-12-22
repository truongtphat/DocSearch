"""The first-run wizard is deleted once it has closed (M14-T12): no QWizard is left alive."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QWizard
from pytestqt.qtbot import QtBot
from shiboken6 import isValid

from docsearch.config.settings import Settings
from docsearch.gui import app as app_module
from docsearch.gui.views.wizard import FirstRunWizard
from tests.gui.search_fakes import english_catalog

pytestmark = pytest.mark.gui


class _Gui:
    """The parts of the GUI container that the wizard uses; the wizard never saves in this test."""

    def __init__(self) -> None:
        self.catalog = english_catalog()
        self.indexer = None

    def save(self, settings: Settings) -> None:
        """Not reached: the wizard is closed without a save."""
        raise AssertionError("the test does not save settings")


def _wizards() -> list[QWizard]:
    return [widget for widget in QApplication.allWidgets() if isinstance(widget, QWizard)]


def test_the_first_run_wizard_is_deleted_after_it_closes(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[QWizard] = []

    def close_at_once(wizard: FirstRunWizard) -> int:
        shown.append(wizard)
        return 0

    monkeypatch.setattr(app_module, "needs_wizard", lambda settings, index_exists: True)
    monkeypatch.setattr(FirstRunWizard, "exec", close_at_once)

    app_module._run_first_run_wizard(Settings(), _Gui())
    assert len(shown) == 1
    QCoreApplication.sendPostedEvents(shown[0], QEvent.Type.DeferredDelete)

    assert not isValid(shown[0])
    assert _wizards() == []


def test_no_wizard_is_shown_when_the_app_has_no_need_of_one(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[QWizard] = []
    monkeypatch.setattr(app_module, "needs_wizard", lambda settings, index_exists: False)
    monkeypatch.setattr(FirstRunWizard, "exec", lambda self: shown.append(self) or 0)

    app_module._run_first_run_wizard(Settings(), _Gui())

    assert shown == []
