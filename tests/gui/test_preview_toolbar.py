"""Preview toolbar (M14-T11): the page and match groups, the actions on the page shown, the toast.

The preview service is a fake (synthetic words, a text unit); the actions are the real
``ActionsViewModel`` with the fakes of ``test_actions``, so the copy really puts text on the fake
clipboard and the print really reaches the fake shell. Paths are fictional.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.search_explain import MatchKind
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import Runner
from docsearch.gui.views.preview_toolbar import PreviewToolbar
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.toast import Toast
from docsearch.platform.opener import PrintUnavailableError
from docsearch.services.preview import PagePreview
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner
from tests.gui.test_actions import FakeCopies, FakeShell, Rig

pytestmark = pytest.mark.gui

FILE = Path("Contracts") / "hop-dong.pdf"
MATCHING_UNITS = (1, 3, 4)
UNIT_COUNT = 5
ACTIONS = (
    "open_at_page",
    "show_in_folder",
    "copy_text",
    "copy_path",
    "print_file",
    "make_searchable_copy",
)


class FakePreview:
    """Every unit is a text unit with one match; units 1, 3 and 4 have a match in the file."""

    def __init__(self, matches_on_page: int = 1) -> None:
        self.matches_on_page = matches_on_page

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        spans = tuple((0, 3) for _ in range(self.matches_on_page))
        return PagePreview(
            image_png=None,
            text="hop dong hop dong",
            highlights=(),
            match_count=self.matches_on_page,
            unit_count=UNIT_COUNT,
            text_spans=spans,
            highlight_kinds=(),
            span_kinds=tuple(MatchKind.EXACT for _ in spans),
        )

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return MATCHING_UNITS

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _hit(path: Path = FILE, unit: int = 1) -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=unit,
        snippet="hop dong",
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def _button(widget: PreviewWidget, text: str) -> QPushButton:
    # M14-T11 fix round 3: the match buttons are glyphs; their tooltip starts with the words.
    for button in widget.findChildren(QPushButton):
        if button.text() == text or button.toolTip().startswith(text):
            return button
    raise AssertionError(f"no button labelled {text!r}")


def _button_tip(widget: PreviewWidget, tip: str) -> QPushButton:
    for button in widget.findChildren(QPushButton):
        if button.toolTip() == tip:
            return button
    raise AssertionError(f"no button with the tip {tip!r}")


def _label_texts(widget: PreviewWidget) -> set[str]:
    return {label.text() for label in widget.findChildren(QLabel)}


def _rig(tmp_path: Path, shell: FakeShell | None = None) -> Rig:
    return Rig(tmp_path, copies=FakeCopies({}), active=None, shell=shell)


def _record_actions(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> dict[str, list[SearchHit]]:
    """Replace each action method by a recorder (before the toolbar takes its bound methods)."""
    calls: dict[str, list[SearchHit]] = {name: [] for name in ACTIONS}
    for name in ACTIONS:
        monkeypatch.setattr(rig.model, name, _recorder(calls[name]))
    return calls


def _recorder(calls: list[SearchHit]) -> Callable[[SearchHit], None]:
    def record(hit: SearchHit) -> None:
        calls.append(hit)

    return record


def _widget(
    qtbot: QtBot,
    *,
    catalog: Catalog | None = None,
    runner: Runner = sync_runner,
    actions: ActionsViewModel | None = None,
    preview: FakePreview | None = None,
) -> tuple[PreviewWidget, PreviewViewModel]:
    vm = PreviewViewModel(service=preview or FakePreview(), runner=runner)
    widget = PreviewWidget(vm, catalog or english_catalog(), actions=actions)
    qtbot.addWidget(widget)
    widget.resize(700, 500)
    widget.show()
    return widget, vm


def test_page_group_steps_through_the_matching_pages(qtbot: QtBot) -> None:
    catalog = english_catalog()
    widget, vm = _widget(qtbot)
    vm.show(_hit(), "hop dong")
    assert "Page 1 / 5" in _label_texts(widget)
    next_page = _button_tip(widget, catalog.t("preview.next_page"))
    next_page.click()
    assert vm.unit == 3
    assert "Page 3 / 5" in _label_texts(widget)
    next_page.click()
    assert vm.unit == 4
    next_page.click()
    assert vm.unit == 1
    assert "Page 1 / 5" in _label_texts(widget)
    _button_tip(widget, catalog.t("preview.prev_page")).click()
    assert vm.unit == 4


def test_match_group_keeps_its_behaviour(qtbot: QtBot) -> None:
    catalog = english_catalog()
    widget, vm = _widget(qtbot, preview=FakePreview(matches_on_page=2))
    vm.show(_hit(), "hop dong")
    assert "match 1/2" in _label_texts(widget)
    _button(widget, catalog.t("preview.next")).click()
    assert vm.highlight_index == 1
    assert "match 2/2" in _label_texts(widget)
    _button(widget, catalog.t("preview.prev")).click()
    assert vm.highlight_index == 0


def test_the_match_label_says_when_the_page_has_no_match(qtbot: QtBot) -> None:
    widget, vm = _widget(qtbot, preview=FakePreview(matches_on_page=0))
    vm.show(_hit(), "hop dong")
    assert english_catalog().t("preview.match_none") in _label_texts(widget)


def test_header_has_the_file_name_and_the_page_with_the_full_path_as_tooltip(
    qtbot: QtBot,
) -> None:
    widget, vm = _widget(qtbot)
    vm.show(_hit(), "hop dong")
    toolbar = widget.findChild(PreviewToolbar)
    assert toolbar is not None
    assert toolbar.title_text == "hop-dong.pdf · Page 1"
    assert any(label.toolTip() == str(FILE) for label in widget.findChildren(QLabel))
    _button_tip(widget, english_catalog().t("preview.next_page")).click()
    assert toolbar.title_text == "hop-dong.pdf · Page 3"


def test_every_former_row_action_is_reachable_and_runs_on_the_page_shown(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = english_catalog()
    rig = _rig(tmp_path)
    calls = _record_actions(rig, monkeypatch)
    widget, vm = _widget(qtbot, actions=rig.model)
    vm.show(_hit(), "hop dong")
    vm.next_page()
    assert vm.unit == 3
    _button(widget, catalog.t("preview.open_page")).click()
    _button(widget, catalog.t("preview.open_folder")).click()
    _button(widget, catalog.t("preview.copy_text")).click()
    more = _button_tip(widget, catalog.t("preview.more"))
    menu = more.menu()
    assert menu is not None
    menu.aboutToShow.emit()
    for entry in menu.actions():
        entry.trigger()
    assert calls["open_at_page"] and calls["show_in_folder"] and calls["copy_text"]
    assert calls["copy_path"] and calls["print_file"] and calls["make_searchable_copy"]
    for name in ACTIONS:
        assert [hit.unit_number for hit in calls[name]] == [3], name
        assert all(hit.file_path == FILE for hit in calls[name]), name


def test_a_menu_entry_without_the_menu_being_shown_does_nothing(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = _rig(tmp_path)
    calls = _record_actions(rig, monkeypatch)
    widget, vm = _widget(qtbot, actions=rig.model)
    vm.show(_hit(), "hop dong")
    menu = _button_tip(widget, english_catalog().t("preview.more")).menu()
    assert menu is not None
    for entry in menu.actions():
        entry.trigger()
    assert not calls["copy_path"] and not calls["print_file"]


def test_buttons_are_disabled_while_nothing_is_shown_and_while_loading(qtbot: QtBot) -> None:
    catalog = english_catalog()
    runner = DeferredRunner()
    widget, vm = _widget(qtbot, runner=runner)
    assert not _button(widget, catalog.t("preview.next")).isEnabled()
    vm.show(_hit(), "hop dong")
    assert not _button(widget, catalog.t("preview.next")).isEnabled()
    runner.run_at(0)
    assert _button(widget, catalog.t("preview.next")).isEnabled()
    assert _button_tip(widget, catalog.t("preview.next_page")).isEnabled()


def test_the_action_buttons_are_disabled_while_nothing_is_shown(
    qtbot: QtBot, tmp_path: Path
) -> None:
    catalog = english_catalog()
    rig = _rig(tmp_path)
    widget, vm = _widget(qtbot, actions=rig.model)
    assert not _button(widget, catalog.t("preview.open_page")).isEnabled()
    vm.show(_hit(), "hop dong")
    assert _button(widget, catalog.t("preview.open_page")).isEnabled()


def test_without_an_actions_view_model_the_action_buttons_are_hidden(qtbot: QtBot) -> None:
    catalog = english_catalog()
    widget, vm = _widget(qtbot)
    vm.show(_hit(), "hop dong")
    assert _button(widget, catalog.t("preview.open_page")).isHidden()
    assert _button(widget, catalog.t("preview.copy_text")).isHidden()
    assert _button_tip(widget, catalog.t("preview.more")).isHidden()
    assert not _button(widget, catalog.t("preview.next")).isHidden()


def test_a_copy_confirms_with_a_toast_on_the_card(qtbot: QtBot, tmp_path: Path) -> None:
    catalog = english_catalog()
    rig = _rig(tmp_path)
    widget, vm = _widget(qtbot, actions=rig.model)
    vm.show(_hit(), "hop dong")
    toast = widget.findChild(Toast)
    assert toast is not None and toast.isHidden()
    _button(widget, catalog.t("preview.copy_text")).click()
    assert rig.model.notice is not None
    assert toast.message == catalog.t("action.copied_text")
    assert not toast.isHidden()


def test_a_failed_print_is_an_error_not_a_toast(qtbot: QtBot, tmp_path: Path) -> None:
    rig = _rig(tmp_path, shell=FakeShell(PrintUnavailableError("printing is not available here")))
    pdf = tmp_path / "hop-dong.pdf"
    pdf.write_bytes(b"")
    widget, vm = _widget(qtbot, actions=rig.model)
    vm.show(_hit(pdf), "hop dong")
    menu = _button_tip(widget, english_catalog().t("preview.more")).menu()
    assert menu is not None
    menu.aboutToShow.emit()
    print_entry = [a for a in menu.actions() if a.text() == english_catalog().t("action.print")]
    print_entry[0].trigger()
    assert rig.model.error == "error.print"
    toast = widget.findChild(Toast)
    assert toast is not None and toast.isHidden()


def test_toolbar_texts_follow_the_language(qtbot: QtBot, tmp_path: Path) -> None:
    catalog = english_catalog()
    widget, vm = _widget(qtbot, catalog=catalog, actions=_rig(tmp_path).model)
    vm.show(_hit(), "hop dong")
    catalog.set_language("vi")
    assert _button(widget, "Kết quả kế tiếp").isEnabled()
    assert "Trang 1 / 5" in _label_texts(widget)
    assert _button(widget, "Mở tại trang này").isEnabled()
    assert _button_tip(widget, "Thêm thao tác").text() == "⋯"


MAX_TOOLBAR_MIN_WIDTH_PX = 480


def test_the_toolbar_does_not_ask_the_window_for_much_width(qtbot: QtBot, tmp_path: Path) -> None:
    """A 1366 px window keeps its width: the toolbar's minimum width stays small (Vietnamese)."""
    catalog = english_catalog()
    catalog.set_language("vi")
    widget, vm = _widget(qtbot, catalog=catalog, actions=_rig(tmp_path).model)
    vm.show(_hit(), "hop dong")
    toolbar = widget.findChild(PreviewToolbar)
    assert toolbar is not None
    width = toolbar.minimumSizeHint().width()
    assert width <= MAX_TOOLBAR_MIN_WIDTH_PX


MAX_TOOLBAR_MIN_HEIGHT_PX = 130


def test_the_toolbar_is_three_rows_high_with_the_vietnamese_texts(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """Title, page and match groups, actions: three rows, so the window keeps its minimum height."""
    catalog = english_catalog()
    catalog.set_language("vi")
    widget, vm = _widget(qtbot, catalog=catalog, actions=_rig(tmp_path).model)
    vm.show(_hit(), "hop dong")
    toolbar = widget.findChild(PreviewToolbar)
    assert toolbar is not None
    assert toolbar.minimumSizeHint().height() <= MAX_TOOLBAR_MIN_HEIGHT_PX


def test_the_match_buttons_are_glyphs_with_the_words_and_the_shortcut_as_tooltip(
    qtbot: QtBot,
) -> None:
    catalog = english_catalog()
    catalog.set_language("vi")
    widget, vm = _widget(qtbot, catalog=catalog)
    vm.show(_hit(), "hop dong")
    previous = _button_tip(widget, "Kết quả trước (Shift+F3)")
    following = _button_tip(widget, "Kết quả kế tiếp (F3)")
    assert previous.text() == "\u2039"
    assert following.text() == "\u203a"
    assert previous.isEnabled() and following.isEnabled()
    following.click()
    assert vm.highlight_index == 0
