"""The AI agent warning dialogs (M12-T06): OK waits for the "I understand" tick; texts per warning.

The dialogs are built and driven without ``exec``. The English texts must be the domain constants.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QCheckBox, QDialogButtonBox
from pytestqt.qtbot import QtBot

from docsearch.domain.agent import CLOUD_WARNING, TEXT_WARNING
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.viewmodels.agents_vm import AgentWarning
from docsearch.gui.views.agent_warning_dialog import AgentWarningDialog
from tests.gui.search_fakes import english_catalog

pytestmark = pytest.mark.gui


def _dialog(qtbot: QtBot, warning: AgentWarning, catalog: Catalog) -> AgentWarningDialog:
    dialog = AgentWarningDialog(warning, catalog)
    qtbot.addWidget(dialog)
    return dialog


def test_ok_is_disabled_until_the_tick_is_set(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.CLOUD, english_catalog())
    assert dialog.ok_button.isEnabled() is False
    dialog.understand_box.setChecked(True)
    assert dialog.ok_button.isEnabled() is True


def test_ok_is_disabled_again_when_the_tick_is_removed(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.TEXT, english_catalog())
    dialog.understand_box.setChecked(True)
    dialog.understand_box.setChecked(False)
    assert dialog.ok_button.isEnabled() is False


def test_cancel_button_is_always_there(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.CLOUD, english_catalog())
    buttons = dialog.findChild(QDialogButtonBox)
    assert buttons is not None
    assert buttons.button(QDialogButtonBox.StandardButton.Cancel).isEnabled() is True


def test_english_cloud_text_is_the_domain_constant(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.CLOUD, english_catalog())
    assert dialog.text() == CLOUD_WARNING
    assert dialog.windowTitle() == "AI agents and cloud AI"


def test_english_text_warning_is_the_domain_constant(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.TEXT, english_catalog())
    assert dialog.text() == TEXT_WARNING
    assert dialog.windowTitle() == "Allow document text?"


def test_tick_box_uses_the_catalog_text(qtbot: QtBot) -> None:
    dialog = _dialog(qtbot, AgentWarning.CLOUD, english_catalog())
    assert dialog.findChild(QCheckBox).text() == "I understand"


def test_vietnamese_texts_come_from_the_vi_catalog(qtbot: QtBot) -> None:
    catalog = load_catalog()
    catalog.set_language("vi")
    dialog = _dialog(qtbot, AgentWarning.TEXT, catalog)
    assert dialog.windowTitle() == "Cho phép đọc nội dung tài liệu?"
    assert dialog.text() == catalog.t("agents.warning_text")
    assert dialog.text() != TEXT_WARNING


def test_language_switch_re_texts_the_open_dialog(qtbot: QtBot) -> None:
    catalog = english_catalog()
    dialog = _dialog(qtbot, AgentWarning.CLOUD, catalog)
    catalog.set_language("vi")
    assert dialog.windowTitle() == "Tác nhân AI và AI trên đám mây"
    assert dialog.findChild(QCheckBox).text() == "Tôi đã hiểu"
