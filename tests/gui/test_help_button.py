"""The Help (?) button shows the user guide in a window inside the app (M8-T15, D-070).

The guide text, the catalog, the actions view model and the main window are real; the opener and
the shell are fakes that fail if anything calls them (the guide is never opened outside the app).
A missing guide shows the "moved or deleted" message and no window. Every window is closed by
``qtbot.addWidget``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QTextDocument
from pytestqt.qtbot import QtBot

from docsearch.gui.actions import ERROR_MOVED, ActionsViewModel
from docsearch.gui.help import UserGuide, user_guide_path
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.search_vm import SearchRequest, SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.help_window import HelpWindow
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.views.top_bar import HELP_KEY, HELP_TIP_KEY
from docsearch.services.daemon import DaemonState
from docsearch.services.export import ExportService
from docsearch.services.opening import OpenService
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, sync_runner

pytestmark = pytest.mark.gui

HEADING_ONE = re.compile(r"^## 1\. (.+)$", re.MULTILINE)
PICTURE_URL = "img/gui/guide-overview.png"


def _first_heading(language: str) -> str:
    """The text of the guide's section 1 heading, read from the guide file itself."""
    match = HEADING_ONE.search(user_guide_path(language).read_text(encoding="utf-8"))
    assert match is not None, f"no section 1 heading in the {language} guide"
    return match.group(1)


class FakeOpener:
    """Fails the test if anything asks for a file to be opened outside the app."""

    def open_at_page(self, path: Path, page: int) -> str:
        raise AssertionError(f"the guide must not be opened outside the app: {path}")

    def show_in_folder(self, path: Path) -> None:
        raise AssertionError(f"the guide must not be shown in a folder: {path}")


class FakeShell:
    """Print and Explorer are not used by the guide; any call is a test failure."""

    def print_file(self, path: Path) -> None:
        raise AssertionError(f"the guide is not printed: {path}")

    def reveal(self, path: Path) -> None:
        raise AssertionError(f"the guide is not revealed: {path}")


class FakeClipboard:
    """Not used by the guide."""

    def set_text(self, text: str) -> None:
        raise AssertionError(f"the guide does not copy text: {text!r}")


class FakeCopies:
    """No result has a searchable copy; the guide never asks for one."""

    def file_id_for(self, path: Path) -> int | None:
        return None

    def ensure_copy(self, file_id: int) -> Path:
        raise AssertionError(f"the guide makes no copy: {file_id}")


class FakeExportSearch:
    """Export is not used by the guide."""

    def search(self, text: str, **kwargs: Any) -> None:
        raise AssertionError(f"the guide runs no search: {text!r}")


class FakeActiveSearch:
    """No search is shown."""

    active_request: SearchRequest | None = None


def _run_now(work: Callable[[], Any], done: Callable[[Any], None]) -> None:
    done(work())


def _actions(tmp_path: Path) -> ActionsViewModel:
    return ActionsViewModel(
        opening=OpenService(opener=FakeOpener(), cache_path=lambda: tmp_path / "cache.json"),
        shell=FakeShell(),
        copies=FakeCopies(),
        export=ExportService(FakeExportSearch()),
        clipboard=FakeClipboard(),
        runner=_run_now,
        search=FakeActiveSearch(),
    )


def _window(qtbot: QtBot, catalog: Catalog, guide: UserGuide) -> MainWindow:
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=lambda args: None, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, on_help=guide.open)
    qtbot.addWidget(window)
    window.show()
    return window


def _click_help(qtbot: QtBot, window: MainWindow, guide: UserGuide) -> HelpWindow | None:
    qtbot.mouseClick(window.top_bar.help_button, Qt.MouseButton.LeftButton)
    shown = guide.shown_window
    if shown is not None:
        qtbot.addWidget(shown)
    return shown


def _guide_window(qtbot: QtBot, language: str, tmp_path: Path) -> tuple[HelpWindow, UserGuide]:
    catalog = load_catalog()
    catalog.set_language(language)
    guide = UserGuide(catalog=catalog, actions=_actions(tmp_path))
    window = _window(qtbot, catalog, guide)
    shown = _click_help(qtbot, window, guide)
    assert shown is not None
    return shown, guide


def test_help_button_shows_the_vietnamese_guide_in_the_vietnamese_ui(
    qtbot: QtBot, tmp_path: Path
) -> None:
    shown, _guide = _guide_window(qtbot, "vi", tmp_path)

    assert shown.isVisible()
    assert shown.windowTitle() == "Hướng dẫn sử dụng"
    assert _first_heading("vi") in shown.browser().toPlainText()
    assert _first_heading("en") not in shown.browser().toPlainText()


def test_help_button_shows_the_english_guide_in_the_english_ui(
    qtbot: QtBot, tmp_path: Path
) -> None:
    shown, _guide = _guide_window(qtbot, "en", tmp_path)

    assert shown.isVisible()
    assert shown.windowTitle() == "User guide"
    assert _first_heading("en") in shown.browser().toPlainText()
    assert _first_heading("vi") not in shown.browser().toPlainText()


def test_switching_the_language_then_clicking_again_shows_the_other_guide(
    qtbot: QtBot, tmp_path: Path
) -> None:
    catalog = load_catalog()
    catalog.set_language("vi")
    guide = UserGuide(catalog=catalog, actions=_actions(tmp_path))
    window = _window(qtbot, catalog, guide)
    first = _click_help(qtbot, window, guide)
    catalog.set_language("en")

    second = _click_help(qtbot, window, guide)

    assert first is not None and second is first
    assert _first_heading("en") in second.browser().toPlainText()
    assert _first_heading("vi") not in second.browser().toPlainText()


def test_a_picture_used_by_the_guide_loads_from_the_guide_folder(
    qtbot: QtBot, tmp_path: Path
) -> None:
    shown, _guide = _guide_window(qtbot, "vi", tmp_path)
    document = shown.browser().document()

    picture = document.resource(QTextDocument.ResourceType.ImageResource, QUrl(PICTURE_URL))

    assert picture is not None
    assert not picture.isNull()


def test_a_missing_guide_shows_the_moved_message_and_no_window(
    qtbot: QtBot, tmp_path: Path
) -> None:
    catalog = load_catalog()
    catalog.set_language("vi")
    actions = _actions(tmp_path)
    guide = UserGuide(
        catalog=catalog, actions=actions, locate=lambda _language: tmp_path / "missing.md"
    )
    window = _window(qtbot, catalog, guide)

    shown = _click_help(qtbot, window, guide)

    assert shown is None
    assert guide.shown_window is None
    assert actions.error == ERROR_MOVED
    assert actions.error is not None
    assert catalog.t(actions.error) == catalog.t("error.moved")


def test_top_bar_help_button_shows_the_question_mark_and_the_catalog_tip(
    qtbot: QtBot, tmp_path: Path
) -> None:
    catalog = load_catalog()
    guide = UserGuide(catalog=catalog, actions=_actions(tmp_path))
    window = _window(qtbot, catalog, guide)

    assert window.top_bar.help_button.text() == "?"
    assert window.top_bar.help_button.toolTip() == catalog.t(HELP_TIP_KEY)
    catalog.set_language("en")
    assert window.top_bar.help_button.toolTip() == "User guide"
    assert catalog.t(HELP_KEY) == "?"
