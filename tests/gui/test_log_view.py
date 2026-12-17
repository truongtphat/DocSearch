"""The Log tab's view (M13-T22): the tab, the toolbar, the table colours, Follow, Copy, Save.

The page is the real ``ActivityPage`` with fake collaborators; the log is the fake of
``test_log_vm``. No sleeping: Follow is driven by ``poll`` and only the 300 ms contains debounce is
waited for. Messages and folder names are fictional.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
)
from pytestqt.qtbot import QtBot

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.log_rows import LogRow, detail_of, entry_text
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.activity_page import ActivityPage
from docsearch.gui.views.log_table import LogTableModel
from docsearch.gui.views.log_toolbar import SearchBox
from docsearch.gui.views.log_view import LogView, detail_text
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.gui.test_log_vm import TODAY, FakeLogSource, entry
from tests.gui.test_main_window_summary import FakeProblems, FakeRuns

pytestmark = pytest.mark.gui

FOLDER = Path("fictional-logs")
TODAY_FILE = FOLDER / log_file_name(TODAY)
MESSAGE_CLEAN = "Indexed folder"
MESSAGE_BAD = "Invoice file could not be read"


class FakeOpener:
    """Records every open request; paths not in ``existing`` raise, as the real opener does."""

    def __init__(self, existing: set[Path] | None = None) -> None:
        self.existing: set[Path] = set() if existing is None else existing
        self.calls: list[tuple[Path, int, bool]] = []

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        self.calls.append((path, page, in_folder))
        if path not in self.existing:
            raise DocSearchError("moved or deleted", path=path)
        return path


def _no_launch(args: Sequence[str]) -> NoReturn:
    raise AssertionError(f"the shell must not start the indexer: {args!r}")


def _page(
    qtbot: QtBot,
    source: FakeLogSource,
    *,
    catalog: Catalog | None = None,
    on_save: Callable[[], None] | None = None,
    opener: FakeOpener | None = None,
) -> tuple[ActivityPage, LogViewModel]:
    text = english_catalog() if catalog is None else catalog
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    vm = LogViewModel(
        source,
        text,
        runner=sync_runner,
        today=lambda: TODAY,
        opener=opener,
        folder=FOLDER,
    )
    page = ActivityPage(
        shell,
        ActivityViewModel(status=FakeRuns(), runner=sync_runner),
        ProblemsViewModel(service=FakeProblems(), runner=sync_runner),
        text,
        log=vm,
        on_save_logs=on_save,
    )
    qtbot.addWidget(page)
    return page, vm


def _shown_log(
    qtbot: QtBot,
    source: FakeLogSource,
    *,
    catalog: Catalog | None = None,
    on_save: Callable[[], None] | None = None,
    opener: FakeOpener | None = None,
) -> tuple[ActivityPage, LogView, LogViewModel]:
    """The page with its Log tab current and shown, so the view has read the log."""
    page, vm = _page(qtbot, source, catalog=catalog, on_save=on_save, opener=opener)
    page.show_log_tab()
    page.show()
    view = page.log_view()
    assert view is not None
    return page, view, vm


def _source() -> FakeLogSource:
    return FakeLogSource(
        {
            TODAY: [
                entry(1, MESSAGE_CLEAN),
                entry(2, MESSAGE_BAD, level="ERROR", extra=("Traceback (most recent call last):",)),
            ]
        }
    )


def _button(view: LogView, text: str) -> QPushButton:
    for button in view.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"no push button reads {text!r}")


def _messages(vm: LogViewModel) -> list[str]:
    return [row.message for row in vm.rows]


def test_log_is_the_third_tab_and_opens_on_a_synthetic_log(qtbot: QtBot) -> None:
    page, view, vm = _shown_log(qtbot, _source())

    tabs = page.findChild(QTabWidget)
    assert tabs is not None
    assert tabs.count() == 3
    assert tabs.tabText(2) == "Log"
    assert view.isVisible()
    assert _messages(vm) == [MESSAGE_CLEAN, MESSAGE_BAD]


def test_the_log_tab_is_absent_without_a_log_view_model(qtbot: QtBot) -> None:
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    page = ActivityPage(
        ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer),
        ActivityViewModel(status=FakeRuns(), runner=sync_runner),
        ProblemsViewModel(service=FakeProblems(), runner=sync_runner),
        english_catalog(),
    )
    qtbot.addWidget(page)

    assert page.log_view() is None
    tabs = page.findChild(QTabWidget)
    assert tabs is not None
    assert tabs.count() == 2


def test_level_and_contains_change_the_rows(qtbot: QtBot) -> None:
    _, view, vm = _shown_log(qtbot, _source())
    day_combo, level_combo = view.findChildren(QComboBox)[:2]
    assert day_combo.count() >= 1

    level_combo.setCurrentIndex(2)  # "Errors"
    assert vm.level == "error"
    assert _messages(vm) == [MESSAGE_BAD]

    level_combo.setCurrentIndex(0)  # "All"
    assert _messages(vm) == [MESSAGE_CLEAN, MESSAGE_BAD]

    box = view.findChild(SearchBox)
    assert box is not None
    box.setText("could not")
    qtbot.waitUntil(lambda: vm.contains == "could not", timeout=2000)  # the 300 ms debounce
    assert _messages(vm) == [MESSAGE_BAD]


def test_escape_clears_the_contains_box_at_once(qtbot: QtBot) -> None:
    _, view, vm = _shown_log(qtbot, _source())
    box = view.findChild(SearchBox)
    assert box is not None
    box.setText("folder")
    QTest.keyClick(box, Qt.Key.Key_Escape)

    assert box.text() == ""
    assert vm.contains is None
    assert _messages(vm) == [MESSAGE_CLEAN, MESSAGE_BAD]


def test_follow_adds_an_appended_line_on_the_next_tick(qtbot: QtBot) -> None:
    source = _source()
    _, view, vm = _shown_log(qtbot, source)
    follow = view.findChild(QCheckBox)
    assert follow is not None
    follow.setChecked(True)
    assert vm.follow is True
    assert view.timer_active is True

    source.append(TODAY, entry(3, "Export finished"))
    view.poll()

    assert _messages(vm)[-1] == "Export finished"
    assert view.isVisible()


def test_hidden_tab_stops_the_timer_and_the_reads(qtbot: QtBot) -> None:
    source = _source()
    _, view, _ = _shown_log(qtbot, source)
    follow = view.findChild(QCheckBox)
    assert follow is not None
    follow.setChecked(True)
    view.hide()
    reads_before = len(source.since_calls)

    view.poll()

    assert view.timer_active is False
    assert len(source.since_calls) == reads_before


def test_copy_puts_the_shown_entries_on_the_clipboard(qtbot: QtBot) -> None:
    _, view, _vm = _shown_log(qtbot, _source())
    _button(view, "Copy").click()

    clipboard = QGuiApplication.clipboard().text()
    assert clipboard.splitlines()[0].endswith(MESSAGE_CLEAN)
    assert MESSAGE_BAD in clipboard
    assert clipboard.count("\n") >= 2  # the traceback line follows the second entry


def test_selected_line_is_shown_in_full(qtbot: QtBot) -> None:
    _, view, vm = _shown_log(qtbot, _source())
    view._table.selectRow(1)

    detail = vm.selected
    assert detail is not None
    assert detail.message == MESSAGE_BAD
    pane = view.findChild(QPlainTextEdit)
    assert pane is not None
    assert pane.isReadOnly()
    assert "Traceback (most recent call last):" in pane.toPlainText()


def test_open_folder_selects_the_shown_day_file_in_explorer(qtbot: QtBot) -> None:
    opener = FakeOpener({TODAY_FILE})
    _, view, _vm = _shown_log(qtbot, _source(), opener=opener)

    _button(view, "Open folder").click()

    assert opener.calls == [(TODAY_FILE, 1, True)]


def test_save_button_calls_the_callback_once(qtbot: QtBot) -> None:
    saved: list[None] = []
    _, view, _vm = _shown_log(qtbot, _source(), on_save=lambda: saved.append(None))

    _button(view, "Save for support").click()

    assert saved == [None]


def test_save_button_is_hidden_without_a_callback(qtbot: QtBot) -> None:
    _, view, _vm = _shown_log(qtbot, _source())

    assert _button(view, "Save for support").isHidden()


def test_every_control_has_a_visible_text_or_an_accessible_name(qtbot: QtBot) -> None:
    _, view, _vm = _shown_log(qtbot, _source())
    controls = [
        *view.findChildren(QPushButton),
        *view.findChildren(QComboBox),
        *view.findChildren(QLineEdit),
        *view.findChildren(QCheckBox),
    ]
    assert controls
    for control in controls:
        named = control.accessibleName() != ""
        texted = getattr(control, "text", lambda: "")() != ""
        assert named or texted, type(control).__name__


def test_language_change_reapplies_the_texts(qtbot: QtBot) -> None:
    catalog = english_catalog()
    _, view, _vm = _shown_log(qtbot, _source(), catalog=catalog)
    english_copy = _button(view, "Copy").text()

    catalog.set_language("vi")

    assert _button(view, catalog.t("log.copy")).text() == catalog.t("log.copy")
    assert catalog.t("log.copy") != english_copy


def test_dispose_stops_the_timer_and_unsubscribes(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, view, vm = _shown_log(qtbot, _source())
    redraws: list[int] = []
    # The view's redraw calls the toolbar's redraw, so counting those counts the view's redraws.
    monkeypatch.setattr(view._toolbar, "redraw", lambda: redraws.append(1))
    vm.set_follow(True)
    before = len(redraws)
    assert before >= 1

    view.dispose()
    vm.set_follow(False)

    assert view.timer_active is False
    assert len(redraws) == before


def test_warning_and_error_lines_are_coloured_from_the_theme() -> None:
    model = LogTableModel(english_catalog())
    model.set_rows(
        [
            LogRow("09:00:01", "cli", "INFO", "fine", "normal", 0),
            LogRow("09:00:02", "cli", "WARNING", "careful", "warning", 1),
            LogRow("09:00:03", "cli", "ERROR", "broken", "error", 2),
        ]
    )

    def colour(row: int) -> str | None:
        brush = model.data(model.index(row, 3), Qt.ItemDataRole.ForegroundRole)
        return brush.color().name() if isinstance(brush, QBrush) else None

    assert colour(0) is None
    assert colour(1) == qcolor(TOKENS.warning).name()
    assert colour(2) == qcolor(TOKENS.danger).name()


def test_detail_text_lists_fields_and_the_extra_lines() -> None:
    catalog = english_catalog()
    line = entry(4, MESSAGE_BAD, level="ERROR", extra=("Traceback (most recent call last):",))
    text = detail_text(catalog, detail_of(line))

    assert "Level: ERROR" in text
    assert f"Message: {MESSAGE_BAD}" in text
    assert text.endswith("Traceback (most recent call last):")
    assert f" {line.level} " in entry_text(line)
