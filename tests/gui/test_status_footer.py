"""The slim status footer on every tab (M14-T06): the state table, one button, the ⋯ menu, the
Overview link, the hotkey hint, the banner dismissal and a narrow window.

Qt is offscreen. The view models are real; the status service and the indexer process are fakes.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QFontMetrics
from PySide6.QtWidgets import QApplication, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import DaemonActivity, FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.theme import LIGHT_TOKENS, ThemeController, set_active_tokens
from docsearch.gui.theme.fonts import load_fonts
from docsearch.gui.viewmodels.activity_vm import StatusLine, status_line
from docsearch.gui.viewmodels.footer_state import (
    FooterDot,
    FooterState,
    PauseButton,
    footer_state,
)
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import TAB_OVERVIEW, MainWindow
from docsearch.gui.widgets.pill import Tone
from docsearch.gui.widgets.status_bar import StatusBar
from docsearch.gui.widgets.tooltips import icon_buttons_without_tooltip
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    incomplete_report,
    sync_runner,
)
from tests.gui.test_theme_light import MIN_PILL_HEIGHT

pytestmark = pytest.mark.gui

RUNNING = DaemonState.RUNNING
STOPPED = DaemonState.STOPPED
DOT_TONE = {
    FooterDot.READY: Tone.SUCCESS,
    FooterDot.BUSY: Tone.NEUTRAL,
    FooterDot.PAUSED: Tone.WARNING,
    FooterDot.STOPPED: Tone.DANGER,
}


def _reading_report(*, paused: bool = False) -> StatusReport:
    return StatusReport(
        indexed=True,
        files_by_state={FileState.OCR_PENDING: 3},
        ocr=OcrProgress(total=10, done=3, paused=paused),
    )


def _scanning_report() -> StatusReport:
    return StatusReport(indexed=True, step=DaemonActivity.SCANNING)


# (id, report, daemon, sentence key, dot, button, button enabled)
STATE_TABLE: list[tuple[str, StatusReport, DaemonState, str, FooterDot, PauseButton, bool]] = [
    (
        "idle",
        StatusReport(indexed=True),
        RUNNING,
        "status.idle",
        FooterDot.READY,
        PauseButton.PAUSE,
        True,
    ),
    (
        "scanning",
        _scanning_report(),
        RUNNING,
        "status.scanning",
        FooterDot.BUSY,
        PauseButton.PAUSE,
        True,
    ),
    (
        "reading",
        _reading_report(),
        RUNNING,
        "status.reading_no_eta",
        FooterDot.BUSY,
        PauseButton.PAUSE,
        True,
    ),
    (
        "ocr_paused",
        _reading_report(paused=True),
        RUNNING,
        "status.paused",
        FooterDot.PAUSED,
        PauseButton.RESUME,
        True,
    ),
    (
        "indexer_stopped",
        StatusReport(indexed=True),
        STOPPED,
        "status.indexer_stopped",
        FooterDot.STOPPED,
        PauseButton.START,
        True,
    ),
    (
        "no_index_running",
        StatusReport(indexed=False),
        RUNNING,
        "status.first_index",
        FooterDot.BUSY,
        PauseButton.NONE,
        False,
    ),
    (
        "no_index_stopped",
        StatusReport(indexed=False),
        STOPPED,
        "status.first_index",
        FooterDot.STOPPED,
        PauseButton.START,
        True,
    ),
]

BUTTON_KEYS = {
    PauseButton.PAUSE: "Pause",
    PauseButton.RESUME: "Resume",
    PauseButton.START: "Resume",
}


class _Status:
    """A status service stand-in: one report that the pause and resume calls change."""

    def __init__(self, report: StatusReport) -> None:
        self.report = report
        self.pauses: list[str] = []

    def snapshot(self) -> StatusReport:
        return self.report

    def pause_ocr(self) -> None:
        self.pauses.append("pause")
        self.report = replace(self.report, ocr=replace(self.report.ocr, paused=True))

    def resume_ocr(self) -> None:
        self.pauses.append("resume")
        self.report = replace(self.report, ocr=replace(self.report.ocr, paused=False))


class _Process:
    """A child process that never exits on its own."""

    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Nothing to end in a test."""


class _Calls:
    """What the footer asked for: indexer launches, wake-ups, Overview and Details."""

    def __init__(self) -> None:
        self.launches: list[str] = []
        self.wakes: list[bool] = []
        self.overview: list[int] = []
        self.details: list[int] = []


def _shell(report: StatusReport, daemon: DaemonState, calls: _Calls) -> ShellViewModel:
    def launch(args: object) -> _Process:
        calls.launches.append("started")
        return _Process()

    indexer = IndexerProcess(
        launcher=launch,
        state=lambda: daemon,
        stop=lambda: None,
        wake=lambda: calls.wakes.append(True),
        sleep=lambda _seconds: None,
        clock=lambda: 0.0,
    )
    # The fake status is duck-typed for the view model, as in test_status_widgets.
    shell = ShellViewModel(
        status=_Status(report),  # type: ignore[arg-type]  # duck-typed fake of StatusService
        indexer=indexer,
        runner=sync_runner,
    )
    shell.refresh()
    return shell


def _bar(
    qtbot: QtBot,
    report: StatusReport,
    daemon: DaemonState = RUNNING,
    *,
    details: bool = True,
    overview: bool = True,
    catalog: Catalog | None = None,
) -> tuple[StatusBar, _Calls]:
    calls = _Calls()
    shell = _shell(report, daemon, calls)
    bar = StatusBar(
        shell,
        english_catalog() if catalog is None else catalog,
        (lambda: calls.details.append(1)) if details else None,
        on_overview=(lambda: calls.overview.append(1)) if overview else None,
    )
    qtbot.addWidget(bar)
    return bar, calls


def _visible_buttons(bar: StatusBar) -> list[QPushButton]:
    return [button for button in bar.findChildren(QPushButton) if not button.isHidden()]


def _line(report: StatusReport, daemon: DaemonState) -> StatusLine:
    return status_line(report, daemon, english_catalog())


@pytest.mark.parametrize("row", STATE_TABLE, ids=[row[0] for row in STATE_TABLE])
def test_every_daemon_state_gives_one_sentence_one_dot_and_one_button(
    row: tuple[str, StatusReport, DaemonState, str, FooterDot, PauseButton, bool],
) -> None:
    _name, report, daemon, key, dot, button, enabled = row
    foot = footer_state(_line(report, daemon), daemon)

    assert foot == FooterState(
        text_key=key,
        params=foot.params,
        dot=dot,
        button=button,
        button_enabled=enabled,
    )


@pytest.mark.parametrize("row", STATE_TABLE, ids=[row[0] for row in STATE_TABLE])
def test_the_footer_draws_the_row_of_the_table(
    qtbot: QtBot, row: tuple[str, StatusReport, DaemonState, str, FooterDot, PauseButton, bool]
) -> None:
    _name, report, daemon, key, dot, button, enabled = row
    bar, _calls = _bar(qtbot, report, daemon)
    catalog = english_catalog()

    assert bar.status_text() == catalog.t(key, **_line(report, daemon).params)
    assert bar._dot.tone is DOT_TONE[dot]
    assert bar._pause.isEnabled() is enabled
    if button is PauseButton.NONE:
        assert bar._pause.isHidden()
    else:
        assert not bar._pause.isHidden()
        assert bar.pause_button_text() == BUTTON_KEYS[button]


@pytest.mark.parametrize(("report", "daemon"), [(row[1], row[2]) for row in STATE_TABLE])
def test_one_control_button_at_most_and_no_start_update_or_details_in_the_row(
    qtbot: QtBot, report: StatusReport, daemon: DaemonState
) -> None:
    bar, _calls = _bar(qtbot, report, daemon)
    catalog = english_catalog()
    texts = {
        catalog.t("control.start"),
        catalog.t("control.update_now"),
        catalog.t("control.details"),
    }

    visible = _visible_buttons(bar)

    assert len(visible) <= 1
    assert all(button.text() not in texts for button in visible)


def test_pause_resume_is_the_only_control_while_ocr_reads(qtbot: QtBot) -> None:
    bar, _calls = _bar(qtbot, _reading_report())

    assert _visible_buttons(bar) == [bar._pause]


def test_stopped_indexer_resume_button_starts_the_indexer(qtbot: QtBot) -> None:
    bar, calls = _bar(qtbot, StatusReport(indexed=True), STOPPED)

    bar._pause.click()

    assert calls.launches == ["started"]


def test_ocr_pause_and_resume_keep_one_button_in_step(qtbot: QtBot) -> None:
    bar, _calls = _bar(qtbot, _reading_report())

    bar._pause.click()
    assert bar.pause_button_text() == "Resume"
    assert bar._dot.tone is Tone.WARNING

    bar._pause.click()
    assert bar.pause_button_text() == "Pause"
    assert bar._dot.tone is Tone.NEUTRAL


def test_the_menu_holds_start_update_and_details_and_each_triggers(qtbot: QtBot) -> None:
    catalog = english_catalog()
    bar, calls = _bar(qtbot, StatusReport(indexed=True), STOPPED)
    menu = bar.menu
    texts = [action.text() for action in menu.menu().actions()]

    assert texts == [
        catalog.t("control.start"),
        catalog.t("control.update_now"),
        catalog.t("control.details"),
    ]
    assert menu.start_action.isEnabled()
    menu.start_action.trigger()
    details = menu.details_action
    assert details is not None
    details.trigger()
    assert calls.launches == ["started"]
    assert calls.details == [1]


def test_start_is_greyed_in_the_menu_while_the_indexer_runs(qtbot: QtBot) -> None:
    bar, calls = _bar(qtbot, _reading_report(), RUNNING)

    assert not bar.menu.start_action.isEnabled()
    bar.menu.update_action.trigger()

    assert calls.wakes == [True]
    assert calls.launches == []


def test_the_menu_has_no_details_entry_without_a_callback(qtbot: QtBot) -> None:
    bar, _calls = _bar(qtbot, _reading_report(), details=False)

    assert bar.menu.details_action is None
    assert [action.text() for action in bar.menu.menu().actions()] == [
        english_catalog().t("control.start"),
        english_catalog().t("control.update_now"),
    ]


def test_the_menu_button_has_a_tooltip_and_the_footer_passes_the_tooltip_check(
    qtbot: QtBot,
) -> None:
    bar, _calls = _bar(qtbot, _reading_report())

    assert bar.menu.toolTip() == "More"
    assert icon_buttons_without_tooltip(bar) == []


def test_clicking_the_sentence_opens_the_overview(qtbot: QtBot) -> None:
    bar, calls = _bar(qtbot, _reading_report())
    bar.show()
    qtbot.waitExposed(bar)

    qtbot.mouseClick(bar.label, Qt.MouseButton.LeftButton)

    assert calls.overview == [1]
    assert bar.label.cursor().shape() == Qt.CursorShape.PointingHandCursor


def test_the_sentence_click_switches_to_the_overview_tab(qtbot: QtBot) -> None:
    window = _window(qtbot, overview=True)
    window.show()
    qtbot.waitExposed(window)

    qtbot.mouseClick(window._activity_bar.label, Qt.MouseButton.LeftButton)

    assert window.current_tab() == TAB_OVERVIEW


def test_the_overview_accessible_name_comes_from_the_catalog(qtbot: QtBot) -> None:
    bar, _calls = _bar(qtbot, _reading_report())

    assert bar.label.accessibleName() == english_catalog().t("status.open_overview")


def _window(
    qtbot: QtBot,
    *,
    hotkey_text: str = "",
    overview: bool = False,
    status: FakeStatusSource | None = None,
    catalog: Catalog | None = None,
) -> MainWindow:
    text = english_catalog() if catalog is None else catalog
    search = SearchViewModel(
        service=FakeSearchService(),
        status=status or FakeStatusSource(),
        index_exists=lambda: True,
        catalog=text,
        runner=sync_runner,
    )
    shell = ShellViewModel(
        status=StatusService(exists=lambda: False),
        indexer=IndexerProcess(
            launcher=lambda _args: _Process(),
            state=lambda: STOPPED,
            stop=lambda: None,
        ),
    )
    window = MainWindow(
        search,
        shell,
        text,
        overview=OverviewViewModel(shell) if overview else None,
        hotkey_text=hotkey_text,
    )
    qtbot.addWidget(window)
    return window


def test_the_hotkey_hint_shows_the_configured_shortcut(qtbot: QtBot) -> None:
    window = _window(qtbot, hotkey_text="Ctrl+Alt+Z")
    window.show()
    qtbot.waitExposed(window)

    assert not window._hotkey_label.isHidden()
    assert window._hotkey_label.text() == "Press Ctrl+Alt+Z to search from anywhere"


def test_the_hotkey_hint_is_hidden_without_a_shortcut(qtbot: QtBot) -> None:
    window = _window(qtbot)

    assert window._hotkey_label.isHidden()
    assert window._hotkey_label.text() == ""


def test_the_incomplete_banner_can_be_dismissed_and_its_text_stays(qtbot: QtBot) -> None:
    window = _window(qtbot, status=FakeStatusSource(incomplete_report(3)))
    banner = window.search_page._banner
    assert not banner.isHidden()

    banner.dismiss_button().click()

    assert banner.isHidden()
    assert "3 files" in banner.text()


def test_the_dismissed_banner_comes_back_only_after_the_count_went_to_zero() -> None:
    status = FakeStatusSource(incomplete_report(2))
    search = SearchViewModel(
        service=FakeSearchService(total=3),
        status=status,
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=sync_runner,
    )
    search.refresh_summary()
    search.dismiss_banner()
    assert search.banner_dismissed is True
    assert search.incomplete_banner is not None  # the text itself is not changed by a dismissal

    status.report = incomplete_report(5)
    search.refresh_summary()
    assert search.banner_dismissed is True  # still incomplete: stays dismissed

    status.report = StatusReport(indexed=True)
    search.refresh_summary()
    assert search.banner_dismissed is False

    status.report = incomplete_report(1)
    search.refresh_summary()
    assert search.banner_dismissed is False
    assert search.incomplete_banner is not None


def test_the_footer_gives_way_and_keeps_its_button_and_menu_whole_when_narrow(qtbot: QtBot) -> None:
    catalog = english_catalog()
    catalog.set_language("vi")
    window = _window(qtbot, catalog=catalog)
    window.show()
    qtbot.waitExposed(window)
    bar = window._activity_bar
    tight = window.statusBar().sizeHint().width() - bar.label.sizeHint().width() // 2
    window.resize(tight, 600)
    qtbot.waitUntil(lambda: window.width() <= tight + 1)

    assert bar.label.width() < bar.label.sizeHint().width()
    assert bar._pause.width() >= bar._pause.sizeHint().width()
    assert bar.menu.width() >= bar.menu.sizeHint().width()
    assert bar.label.toolTip() == bar.label.text()


def test_the_footer_texts_follow_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    bar, _calls = _bar(qtbot, _reading_report(), catalog=catalog)
    assert bar.menu.toolTip() == "More"

    catalog.set_language("vi")

    assert bar.menu.toolTip() == catalog.t("footer.more")
    assert bar.menu.toolTip() != "More"


@pytest.mark.parametrize("name", ["light", "dark"])
def test_the_footer_button_and_menu_fit_in_both_themes(qtbot: QtBot, name: str) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    sheet = app.styleSheet()
    controller = ThemeController(app, load_fonts(QFontDatabase()), name, lambda: "light")
    try:
        bar, _calls = _bar(qtbot, _reading_report())
        bar.show()
        app.processEvents()
        bar.ensurePolished()
        metrics = QFontMetrics(bar._pause.font())
        text_height = metrics.ascent() + metrics.descent()

        assert bar._pause.sizeHint().height() >= text_height, name
        assert bar.menu.sizeHint().height() >= text_height, name
        assert bar._dot.sizeHint().height() >= MIN_PILL_HEIGHT, name
    finally:
        controller.deleteLater()
        set_active_tokens(LIGHT_TOKENS)
        app.setStyleSheet(sheet)
