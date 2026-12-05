"""Dialogs and panels in the new look (M8-T07), offscreen: cards, primary buttons, roles.

The view models run on fakes. The tests look widgets up by type and text only; they check the
properties the stylesheet paints and that no Qt stylesheet warning is printed.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QWidget,
    QWizard,
)
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, apply_theme, build_stylesheet
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.views.summary_banner import SummaryBanner
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.problem_list import ProblemListWidget
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_problems_vm import FakeProblemService
from tests.gui.test_settings_vm import FakeIndexer, FakeMaintenance, FakeSave, Log
from tests.gui.test_status_widgets import FakeStatus, _bar
from tests.gui.test_summary_vm import SUMMARY, FakeSummaryService

pytestmark = pytest.mark.gui

STYLESHEET_WARNING = "Could not parse"


@pytest.fixture
def themed() -> Iterator[QApplication]:
    """The application with the real theme; its style, palette, font and stylesheet are restored."""
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    font = QFont(app.font())
    sheet = app.styleSheet()
    style = app.style().name()
    palette = QPalette(app.palette())
    apply_theme(app)
    yield app
    app.setStyleSheet(sheet)
    # Setting a style replaces the style object; live widgets then crash, so set it only on change.
    if app.style().name() != style:
        app.setStyle(style)
    app.setPalette(palette)
    app.setFont(font)


@contextmanager
def _qt_messages() -> Iterator[list[str]]:
    """Every Qt message printed while the block runs, in order."""
    messages: list[str] = []

    def record(mode: QtMsgType, context: Any, message: str) -> None:
        messages.append(message)

    previous = qInstallMessageHandler(record)
    try:
        yield messages
    finally:
        qInstallMessageHandler(previous)


def _settings_dialog(qtbot: QtBot) -> SettingsDialog:
    log = Log()
    catalog: Catalog = english_catalog()
    vm = SettingsViewModel(
        base=Settings(),
        save=FakeSave(log),
        indexer=FakeIndexer(log),
        maintenance=FakeMaintenance(log),
        catalog=catalog,
    )
    dialog = SettingsDialog(vm, catalog)
    qtbot.addWidget(dialog)
    return dialog


def _wizard(qtbot: QtBot) -> FirstRunWizard:
    vm = WizardViewModel(base=Settings(), save=lambda _s: None, indexer=FakeIndexer(Log()))
    wizard = FirstRunWizard(vm, english_catalog())
    qtbot.addWidget(wizard)
    return wizard


def _problem_list(qtbot: QtBot) -> ProblemListWidget:
    problems = ProblemsViewModel(FakeProblemService([]), runner=sync_runner)
    widget = ProblemListWidget(problems, english_catalog())
    qtbot.addWidget(widget)
    return widget


def _banner(qtbot: QtBot) -> SummaryBanner:
    catalog = english_catalog()
    vm = SummaryViewModel(FakeSummaryService(SUMMARY), runner=sync_runner)
    banner = SummaryBanner(vm, catalog)
    qtbot.addWidget(banner)
    return banner


def _card_titles(widget: QWidget) -> list[str]:
    """The text of every title label inside the cards of ``widget``."""
    return [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.property("role") == "title" and label.text()
    ]


def test_settings_dialog_groups_its_fields_in_cards(qtbot: QtBot, themed: QApplication) -> None:
    dialog = _settings_dialog(qtbot)

    assert len(dialog.findChildren(Card)) >= 3
    titles = _card_titles(dialog)
    assert english_catalog().t("settings.group_folders") in titles
    assert english_catalog().t("settings.group_ocr") in titles
    assert english_catalog().t("settings.group_schedule") in titles


def test_settings_ok_button_is_primary(qtbot: QtBot, themed: QApplication) -> None:
    dialog = _settings_dialog(qtbot)

    buttons = dialog.findChild(QDialogButtonBox)
    assert buttons is not None
    ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
    cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    assert ok is not None and cancel is not None
    assert ok.property("primary") is True
    assert cancel.property("primary") is not True


def test_settings_dialog_is_wide_enough(qtbot: QtBot, themed: QApplication) -> None:
    dialog = _settings_dialog(qtbot)

    assert dialog.minimumWidth() >= TOKENS.dialog_min_width
    dialog.show()
    themed.processEvents()
    assert dialog.width() >= 560


def test_wizard_is_wide_enough(qtbot: QtBot, themed: QApplication) -> None:
    wizard = _wizard(qtbot)

    assert wizard.minimumWidth() >= TOKENS.wizard_min_width
    wizard.show()
    themed.processEvents()
    assert wizard.width() >= 640


def test_checkbox_indicator_rule_present() -> None:
    sheet = build_stylesheet(TOKENS)
    assert "QCheckBox::indicator" in sheet
    assert ":checked" in sheet


def test_wizard_pages_sit_in_one_card_each(qtbot: QtBot, themed: QApplication) -> None:
    wizard = _wizard(qtbot)

    for index in range(2):
        assert len(wizard.page(index).findChildren(Card)) == 1


def test_wizard_next_and_finish_buttons_are_primary(qtbot: QtBot, themed: QApplication) -> None:
    wizard = _wizard(qtbot)

    for which in (QWizard.WizardButton.NextButton, QWizard.WizardButton.FinishButton):
        button = wizard.button(which)
        assert button is not None
        assert button.property("primary") is True


def test_problem_list_sits_in_a_card_and_retry_all_is_primary(
    qtbot: QtBot, themed: QApplication
) -> None:
    widget = _problem_list(qtbot)

    assert len(widget.findChildren(Card)) == 1
    retry_all = [
        button
        for button in widget.findChildren(QPushButton)
        if button.text() == english_catalog().t("problems.retry_all")
    ]
    assert len(retry_all) == 1
    assert retry_all[0].property("primary") is True


def test_banner_is_a_notice(qtbot: QtBot, themed: QApplication) -> None:
    banner = _banner(qtbot)

    assert banner.property("role") == "notice"


def test_status_line_is_muted_text(qtbot: QtBot, themed: QApplication) -> None:
    bar, _shell, _launches, _wakes = _bar(qtbot, FakeStatus())

    assert bar.label.property("role") == "muted"


def test_every_dialog_opens_without_a_stylesheet_warning(
    qtbot: QtBot, themed: QApplication
) -> None:
    with _qt_messages() as messages:
        widgets: list[QWidget] = [
            _settings_dialog(qtbot),
            _wizard(qtbot),
            _problem_list(qtbot),
            _banner(qtbot),
        ]
        for widget in widgets:
            widget.show()
        themed.processEvents()

    assert not [message for message in messages if STYLESHEET_WARNING in message]
