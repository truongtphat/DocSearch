"""First-run wizard, page by page (M14-T18): languages, re-texting, folder boxes, finish, cancel.

The buttons are clicked here. The keyboard-only path, the layout and the main window after Finish
are in ``test_wizard_keyboard.py``. Folders are temporary folders with fictional names.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QCheckBox, QDialog, QFileDialog, QLabel, QPushButton, QWizard
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.viewmodels.source_folders import FOLDER_NESTED
from docsearch.gui.viewmodels.wizard_vm import SAVE_FAILED_KEY, SuggestedFolder
from docsearch.gui.views.wizard_language_page import LanguageCard, LanguagePage
from docsearch.gui.widgets.path_label import ElidedPathLabel
from tests.gui.wizard_support import WizardRig, build_wizard, make_folder

pytestmark = pytest.mark.gui

DOCUMENTS_KEY = "wizard.folder_documents"
DESKTOP_KEY = "wizard.folder_desktop"
BACK = QWizard.WizardButton.BackButton
NEXT = QWizard.WizardButton.NextButton
FINISH = QWizard.WizardButton.FinishButton
CANCEL = QWizard.WizardButton.CancelButton


def _suggested(documents: Path, desktop: Path) -> tuple[SuggestedFolder, ...]:
    return (SuggestedFolder(DOCUMENTS_KEY, documents), SuggestedFolder(DESKTOP_KEY, desktop))


def _card(rig: WizardRig, code: str) -> LanguageCard:
    page = rig.wizard.page(0)
    assert isinstance(page, LanguagePage)
    return next(card for card in page.cards() if card.code == code)


def _boxes(rig: WizardRig) -> list[QCheckBox]:
    return rig.wizard.findChildren(QCheckBox)


def _button_texts(rig: WizardRig) -> dict[QWizard.WizardButton, str]:
    return {which: rig.wizard.button(which).text() for which in (BACK, NEXT, FINISH, CANCEL)}


def _label_texts(rig: WizardRig) -> list[str]:
    return [label.text() for label in rig.wizard.findChildren(QLabel)]


def _add_button(rig: WizardRig) -> QPushButton:
    return next(
        button
        for button in rig.wizard.findChildren(QPushButton)
        if button.text() == rig.catalog.t("wizard.add")
    )


def _choose_folder(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a, **_k: str(folder))


@pytest.mark.parametrize("language", ["vi", "en"])
def test_page_one_shows_both_languages_whatever_the_current_one_is(
    qtbot: QtBot, language: str
) -> None:
    rig = build_wizard(qtbot, language=language)

    title = rig.wizard.page(0).title()
    assert "Ngôn ngữ" in title and "Language" in title
    hint = rig.catalog.t("wizard.language_hint")
    assert "Chọn ngôn ngữ" in hint and "Choose the language" in hint
    assert hint in _label_texts(rig)


@pytest.mark.parametrize("language", ["vi", "en"])
def test_the_two_cards_are_exclusive_checkable_buttons_and_the_current_language_is_checked(
    qtbot: QtBot, language: str
) -> None:
    rig = build_wizard(qtbot, language=language)
    page = rig.wizard.page(0)
    assert isinstance(page, LanguagePage)

    cards = page.cards()
    assert [card.text() for card in cards] == ["Tiếng Việt", "English"]
    assert all(card.isCheckable() for card in cards)
    assert [card.code for card in cards if card.isChecked()] == [language]
    other = _card(rig, "en" if language == "vi" else "vi")
    other.click()
    assert [card.code for card in cards if card.isChecked()] == [other.code]


def test_choosing_a_card_retexts_every_page_and_every_button(qtbot: QtBot) -> None:
    rig = build_wizard(qtbot, language="vi")

    _card(rig, "en").click()

    assert rig.catalog.language == "en"
    assert rig.vm.language == "en"
    assert rig.wizard.windowTitle() == "Set up DocSearch"
    assert rig.wizard.page(1).title() == "Folders with your documents"
    assert rig.wizard.page(2).title() == "Start reading"
    assert _button_texts(rig) == {
        BACK: "Back",
        NEXT: "Next",
        FINISH: "Start reading",
        CANCEL: "Cancel",
    }
    _card(rig, "vi").click()
    assert _button_texts(rig) == {
        BACK: "Quay lại",
        NEXT: "Tiếp",
        FINISH: "Bắt đầu đọc",
        CANCEL: "Hủy",
    }
    assert rig.wizard.page(1).title() == "Các thư mục chứa tài liệu"


def test_suggested_boxes_start_unticked_and_show_the_real_path(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    desktop = make_folder(tmp_path, "Desktop")
    rig = build_wizard(qtbot, suggested=_suggested(documents, desktop))

    rig.wizard.next()
    boxes = _boxes(rig)
    assert [box.text() for box in boxes] == ["Tài liệu (Documents)", "Màn hình nền (Desktop)"]
    assert not any(box.isChecked() for box in boxes)
    assert rig.vm.roots == ()
    shown = {label.full_text() for label in rig.wizard.findChildren(ElidedPathLabel)}
    assert {str(documents), str(desktop)} <= shown


def test_a_folder_already_in_the_settings_starts_ticked(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    desktop = make_folder(tmp_path, "Desktop")
    base = Settings(ui_language="vi", roots=(documents,))
    rig = build_wizard(qtbot, base=base, suggested=_suggested(documents, desktop))

    rig.wizard.next()
    assert [box.isChecked() for box in _boxes(rig)] == [True, False]


def test_ticking_adds_the_folder_and_unticking_removes_it(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, suggested=_suggested(documents, tmp_path / "Desktop"))
    rig.wizard.next()
    box = _boxes(rig)[0]

    box.click()
    assert box.isChecked() is True
    assert rig.vm.roots == (documents,)
    box.click()
    assert box.isChecked() is False
    assert rig.vm.roots == ()


def test_a_suggested_folder_that_does_not_exist_is_left_out(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    missing = tmp_path / "Desktop"
    rig = build_wizard(qtbot, suggested=_suggested(documents, missing))

    rig.wizard.next()
    assert [box.text() for box in _boxes(rig)] == ["Tài liệu (Documents)"]
    shown = {label.full_text() for label in rig.wizard.findChildren(ElidedPathLabel)}
    assert str(missing) not in shown


def test_an_overlap_is_refused_with_the_usual_message_and_the_box_goes_back(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = make_folder(tmp_path, "Home")
    documents = make_folder(home, "Documents")
    rig = build_wizard(qtbot, suggested=(SuggestedFolder(DOCUMENTS_KEY, documents),))
    rig.wizard.next()
    _choose_folder(monkeypatch, home)
    _add_button(rig).click()
    assert rig.vm.roots == (home,)

    box = _boxes(rig)[0]
    box.click()

    assert box.isChecked() is False
    assert rig.vm.roots == (home,)
    assert rig.catalog.t(FOLDER_NESTED) in _label_texts(rig)


def test_no_folder_is_chosen_for_the_user_and_next_waits_for_one(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, suggested=_suggested(documents, tmp_path / "Desktop"))
    rig.wizard.next()

    assert rig.wizard.currentId() == 1
    assert rig.vm.roots == ()
    assert rig.wizard.button(NEXT).isEnabled() is False


def test_finish_saves_the_folders_and_the_language_in_one_save_and_starts_once(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, suggested=_suggested(documents, tmp_path / "Desktop"))
    _card(rig, "en").click()
    rig.wizard.next()
    _boxes(rig)[0].click()
    rig.wizard.next()

    rig.wizard.button(FINISH).click()

    assert rig.wizard.result() == QDialog.DialogCode.Accepted
    assert len(rig.save.saved) == 1
    saved = rig.save.saved[0]
    assert saved.roots == (documents,)
    assert saved.ui_language == "en"
    assert rig.indexer.starts == 1


def test_a_failed_save_keeps_the_wizard_open_and_starts_nothing(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, suggested=_suggested(documents, tmp_path / "Desktop"), fail_save=True)
    rig.wizard.next()
    _boxes(rig)[0].click()
    rig.wizard.next()

    rig.wizard.button(FINISH).click()

    assert rig.wizard.result() != QDialog.DialogCode.Accepted
    assert rig.wizard.currentPage() is rig.wizard.page(2)
    assert rig.catalog.t(SAVE_FAILED_KEY) in _label_texts(rig)
    assert rig.indexer.starts == 0


def test_cancel_saves_nothing_and_puts_back_the_language_of_the_settings(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(documents, tmp_path / "x"))
    _card(rig, "en").click()
    rig.wizard.next()
    _boxes(rig)[0].click()

    rig.wizard.button(CANCEL).click()

    assert rig.wizard.result() != QDialog.DialogCode.Accepted
    assert rig.save.saved == []
    assert rig.indexer.starts == 0
    assert rig.catalog.language == "vi"
    assert rig.vm.language == "vi"


def test_closing_the_window_saves_nothing_either(qtbot: QtBot, tmp_path: Path) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="vi", suggested=_suggested(documents, tmp_path / "x"))
    _card(rig, "en").click()
    rig.wizard.next()
    _boxes(rig)[0].click()

    rig.wizard.close()

    assert rig.save.saved == []
    assert rig.indexer.starts == 0
    assert rig.catalog.language == "vi"
