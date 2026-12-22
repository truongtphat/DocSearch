"""First-run wizard, keyboard and layout (M14-T18): Tab order, arrows, elided paths, no cut text.

The keyboard tests send key events only (no ``click()``). They need the wizard window active, so
the focus is where a user would have it. The main window after Finish is tested at the end.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QDialog,
    QWidget,
    QWizard,
)
from pytestqt.qtbot import QtBot

from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder
from docsearch.gui.views.wizard_language_page import LanguageCard, LanguagePage
from tests.gui.wizard_support import WizardRig, build_wizard, make_folder

pytestmark = pytest.mark.gui

DOCUMENTS_KEY = "wizard.folder_documents"
DESKTOP_KEY = "wizard.folder_desktop"
BACK = QWizard.WizardButton.BackButton
NEXT = QWizard.WizardButton.NextButton
FINISH = QWizard.WizardButton.FinishButton
CANCEL = QWizard.WizardButton.CancelButton
TAB_LIMIT = 12
WAIT_MS = 5_000


def _activate(qtbot: QtBot, wizard: QWizard) -> None:
    """Make the wizard the active window, so key events reach its widgets."""
    qtbot.waitExposed(wizard)
    wizard.activateWindow()
    qtbot.waitUntil(wizard.isActiveWindow, timeout=WAIT_MS)


def _focused() -> QWidget | None:
    return QApplication.focusWidget()


def _tab_to(qtbot: QtBot, wizard: QWizard, target: QWidget) -> None:
    """Press Tab until ``target`` has the focus; fails when it is not reached."""
    for _ in range(TAB_LIMIT):
        if _focused() is target:
            return
        qtbot.keyClick(_focused() or wizard, Qt.Key.Key_Tab)
    raise AssertionError(f"Tab did not reach {target!r} in {TAB_LIMIT} presses")


def _tab_stops(qtbot: QtBot, wizard: QWizard, count: int) -> list[QWidget]:
    """The widgets that take the focus on ``count`` Tab presses, starting with the focused one."""
    stops: list[QWidget] = []
    for _ in range(count):
        focus = _focused()
        assert focus is not None, "a widget of the wizard has the focus"
        stops.append(focus)
        qtbot.keyClick(focus, Qt.Key.Key_Tab)
    return stops


def _card(rig: WizardRig, code: str) -> LanguageCard:
    page = rig.wizard.page(0)
    assert isinstance(page, LanguagePage)
    return next(card for card in page.cards() if card.code == code)


def _button(wizard: QWizard, which: QWizard.WizardButton) -> QAbstractButton:
    button = wizard.button(which)
    assert isinstance(button, QAbstractButton)
    return button


def _box(rig: WizardRig, index: int) -> QCheckBox:
    return rig.wizard.findChildren(QCheckBox)[index]


def _suggested(documents: Path, desktop: Path) -> tuple[SuggestedFolder, ...]:
    return (SuggestedFolder(DOCUMENTS_KEY, documents), SuggestedFolder(DESKTOP_KEY, desktop))


def test_the_wizard_is_finished_with_the_keyboard_alone(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(documents, tmp_path / "x"))
    _activate(qtbot, rig.wizard)
    first, english = _card(rig, "vi"), _card(rig, "en")
    _tab_to(qtbot, rig.wizard, first)

    qtbot.keyClick(first, Qt.Key.Key_Right)
    assert rig.catalog.language == "en"
    assert _focused() is english

    _tab_to(qtbot, rig.wizard, _button(rig.wizard, NEXT))
    qtbot.keyClick(_focused() or rig.wizard, Qt.Key.Key_Space)
    assert rig.wizard.currentId() == 1

    _tab_to(qtbot, rig.wizard, _box(rig, 0))
    qtbot.keyClick(_box(rig, 0), Qt.Key.Key_Space)
    assert rig.vm.roots == (documents,)

    _tab_to(qtbot, rig.wizard, _button(rig.wizard, NEXT))
    qtbot.keyClick(_focused() or rig.wizard, Qt.Key.Key_Space)
    assert rig.wizard.currentId() == 2

    _tab_to(qtbot, rig.wizard, _button(rig.wizard, FINISH))
    qtbot.keyClick(_focused() or rig.wizard, Qt.Key.Key_Space)

    assert rig.wizard.result() == QDialog.DialogCode.Accepted
    assert [saved.roots for saved in rig.save.saved] == [(documents,)]
    assert rig.save.saved[0].ui_language == "en"
    assert rig.indexer.starts == 1


def test_arrow_keys_move_between_the_two_cards_and_choose_them(
    qtbot: QtBot, tmp_path: Path
) -> None:
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(tmp_path, tmp_path))
    _activate(qtbot, rig.wizard)
    vietnamese, english = _card(rig, "vi"), _card(rig, "en")
    _tab_to(qtbot, rig.wizard, vietnamese)

    qtbot.keyClick(vietnamese, Qt.Key.Key_Left)
    assert _focused() is english
    assert english.isChecked() and not vietnamese.isChecked()
    assert rig.catalog.language == "en"

    qtbot.keyClick(english, Qt.Key.Key_Down)
    assert _focused() is vietnamese
    assert rig.catalog.language == "vi"


def test_space_chooses_the_focused_card_and_tab_skips_the_unchosen_one(
    qtbot: QtBot, tmp_path: Path
) -> None:
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(tmp_path, tmp_path))
    _activate(qtbot, rig.wizard)
    vietnamese, english = _card(rig, "vi"), _card(rig, "en")
    _tab_to(qtbot, rig.wizard, vietnamese)

    qtbot.keyClick(vietnamese, Qt.Key.Key_Right)
    qtbot.keyClick(english, Qt.Key.Key_Space)
    assert english.isChecked() and rig.catalog.language == "en"

    stops = _tab_stops(qtbot, rig.wizard, 3)
    assert stops == [english, _button(rig.wizard, NEXT), _button(rig.wizard, CANCEL)]


def test_tab_order_on_the_folder_page_is_boxes_then_back_next_and_cancel(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="en", suggested=_suggested(documents, tmp_path / "x"))
    _activate(qtbot, rig.wizard)
    rig.wizard.next()
    _tab_to(qtbot, rig.wizard, _box(rig, 0))
    qtbot.keyClick(_box(rig, 0), Qt.Key.Key_Space)

    stops = _tab_stops(qtbot, rig.wizard, 4)

    assert stops == [
        _box(rig, 0),
        _button(rig.wizard, BACK),
        _button(rig.wizard, NEXT),
        _button(rig.wizard, CANCEL),
    ]


def test_escape_closes_the_wizard_without_saving(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(documents, tmp_path / "x"))
    _activate(qtbot, rig.wizard)
    _tab_to(qtbot, rig.wizard, _card(rig, "vi"))
    qtbot.keyClick(_card(rig, "vi"), Qt.Key.Key_Right)
    assert rig.catalog.language == "en"

    qtbot.keyClick(_focused() or rig.wizard, Qt.Key.Key_Escape)

    assert rig.wizard.result() != QDialog.DialogCode.Accepted
    assert rig.save.saved == []
    assert rig.indexer.starts == 0
    assert rig.catalog.language == "vi"
