"""First-run wizard, layout and the main window after Finish (M14-T18).

Long paths are elided with the full path as tooltip; no text is cut off on any page at the minimum
size, in either language; after Finish the main window is on Search and shows the banner. The
keyboard journey is in ``test_wizard_keyboard.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QLabel,
    QPushButton,
    QWidget,
    QWizard,
)
from pytestqt.qtbot import QtBot

from docsearch.config.settings import Settings
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import TOKENS, apply_theme
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder
from docsearch.gui.views.main_window import TAB_SEARCH, MainWindow
from docsearch.gui.widgets.path_label import ElidedPathLabel
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    incomplete_report,
    sync_runner,
)
from tests.gui.wizard_support import WizardRig, build_wizard, make_folder

pytestmark = pytest.mark.gui

DOCUMENTS_KEY = "wizard.folder_documents"
DESKTOP_KEY = "wizard.folder_desktop"
FINISH = QWizard.WizardButton.FinishButton
WAIT_MS = 5_000


def _suggested(documents: Path, desktop: Path) -> tuple[SuggestedFolder, ...]:
    return (SuggestedFolder(DOCUMENTS_KEY, documents), SuggestedFolder(DESKTOP_KEY, desktop))


def _activate(qtbot: QtBot, wizard: QWizard) -> None:
    """Make the wizard the active window, as it is for a user at the keyboard."""
    qtbot.waitExposed(wizard)
    wizard.activateWindow()
    qtbot.waitUntil(wizard.isActiveWindow, timeout=WAIT_MS)


def _box(rig: WizardRig, index: int) -> QCheckBox:
    return rig.wizard.findChildren(QCheckBox)[index]


def test_long_paths_are_elided_and_keep_the_full_path_as_tooltip(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Ho-so-khach-hang-" + "nam-2024-quy-bon-" * 6)
    base = Settings(ui_language="vi", roots=(documents,))
    rig = build_wizard(qtbot, base=base, suggested=_suggested(documents, tmp_path / "x"))
    rig.wizard.resize(TOKENS.wizard_min_width, TOKENS.wizard_min_height)
    rig.wizard.next()
    QApplication.processEvents()

    shown = [
        label
        for label in rig.wizard.findChildren(ElidedPathLabel)
        if label.full_text() == str(documents)
    ]
    assert shown, "the chosen folder is listed with its path"
    for label in shown:
        assert label.toolTip() == str(documents)
        assert "…" in label.text()
        assert label.fontMetrics().horizontalAdvance(label.text()) <= label.width()


def _visible_widgets(wizard: QWizard) -> list[QWidget]:
    return [
        widget
        for widget in wizard.findChildren(QWidget)
        if widget.isVisible() and isinstance(widget, (QLabel, QPushButton, QCheckBox))
    ]


def _cut_off(widget: QWidget) -> bool:
    """True when the widget is too small for its own text (a wrapped label or a button)."""
    if isinstance(widget, QLabel) and widget.wordWrap() and widget.text():
        return widget.heightForWidth(widget.width()) > widget.height()
    if isinstance(widget, QLabel):
        return (
            bool(widget.text())
            and widget.fontMetrics().horizontalAdvance(widget.text()) > widget.width()
        )
    if isinstance(widget, (QPushButton, QCheckBox)):
        return widget.minimumSizeHint().width() > widget.width()
    return False


@pytest.mark.parametrize("language", ["vi", "en"])
def test_no_text_is_cut_off_on_any_page_at_the_minimum_size(
    qtbot: QtBot, tmp_path: Path, language: str
) -> None:
    documents = make_folder(tmp_path, "Documents")
    desktop = make_folder(tmp_path, "Desktop")
    base = Settings(ui_language=language, roots=(documents,))
    rig = build_wizard(
        qtbot, language=language, base=base, suggested=_suggested(documents, desktop)
    )
    rig.wizard.resize(TOKENS.wizard_min_width, TOKENS.wizard_min_height)
    for page_id in rig.wizard.pageIds():
        rig.wizard.setCurrentId(page_id)
        QApplication.processEvents()
        visible = _visible_widgets(rig.wizard)
        assert len(visible) >= 3, f"page {page_id} shows its texts"
        cut = [type(widget).__name__ for widget in visible if _cut_off(widget)]
        assert cut == [], f"page {page_id} cuts text in {language}"
    assert rig.wizard.width() >= TOKENS.wizard_min_width
    assert rig.wizard.height() >= TOKENS.wizard_min_height


def test_after_finish_the_main_window_opens_on_search_and_shows_the_banner(
    qtbot: QtBot, tmp_path: Path
) -> None:
    documents = make_folder(tmp_path, "Documents")
    rig = build_wizard(qtbot, language="en", suggested=_suggested(documents, tmp_path / "x"))
    _activate(qtbot, rig.wizard)
    rig.wizard.next()
    _box(rig, 0).click()
    rig.wizard.next()
    rig.wizard.button(FINISH).click()
    assert rig.wizard.result() == QDialog.DialogCode.Accepted

    window = _main_window(qtbot, rig)

    assert window.current_tab() == TAB_SEARCH
    banner = window.search_page._banner
    assert banner.isHidden() is False
    assert "3 files" in banner.text()


def _main_window(qtbot: QtBot, rig: WizardRig) -> MainWindow:
    """The main window the app opens after the wizard, on a fake index that still has OCR to do."""

    def no_launch(_args: object) -> None:
        raise AssertionError("the main window does not start the indexer")

    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(incomplete_report(3)),
        index_exists=lambda: True,
        catalog=rig.catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, rig.catalog)
    qtbot.addWidget(window)
    window.show()
    return window


@pytest.fixture
def themed(qapp: QApplication) -> Iterator[None]:
    """The light theme for one test; the app style is put back afterwards."""
    before = qapp.styleSheet()
    apply_theme(qapp)
    yield
    qapp.setStyleSheet(before)


def test_the_main_button_is_painted_in_the_primary_colour(qtbot: QtBot, themed: None) -> None:
    wizard = build_wizard(qtbot).wizard
    picture = wizard.button(QWizard.WizardButton.NextButton).grab().toImage()

    assert picture.pixelColor(8, picture.height() // 2).name().upper() == TOKENS.primary.upper()
