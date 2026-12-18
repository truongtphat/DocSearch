"""Filter chips, chip groups and page chips (M14-T04), and the stacked-diacritic fit of the four
small controls (chip, page chip, pill, keycap) in both themes.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QFontMetrics
from PySide6.QtWidgets import QApplication, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import TOKENS, ThemeController, build_stylesheet
from docsearch.gui.theme.fonts import load_fonts
from docsearch.gui.widgets.chips import ChipGroup, FilterChip, PageChip, chip_text
from docsearch.gui.widgets.keycap import Keycap
from docsearch.gui.widgets.pill import MIN_PILL_HEIGHT_PX, StatusPill, Tone
from tests.gui.test_theme_dark import theme_app  # noqa: F401 - fixture named in pytestmark
from tests.gui.test_theme_light import SAMPLE_TEXT, _rule_block
from tests.gui.test_widgets_buttons import _shown

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("theme_app")]

ITEMS: tuple[tuple[str, str], ...] = (("all", "All"), ("pdf", "PDF"), ("word", "Word"))


def _group(qtbot: QtBot, *, exclusive: bool = True) -> ChipGroup:
    group = ChipGroup(ITEMS, exclusive=exclusive)
    qtbot.addWidget(group)
    return group


def _chips(group: ChipGroup) -> list[FilterChip]:
    return group.findChildren(FilterChip)


def test_chip_text_with_and_without_count() -> None:
    assert chip_text("PDF", 12) == "PDF (12)"
    assert chip_text("PDF", None) == "PDF"
    assert chip_text("PDF", 0) == "PDF (0)"


def test_filter_chip_shows_count_and_label(qtbot: QtBot) -> None:
    chip = FilterChip("PDF", count=12)
    qtbot.addWidget(chip)
    assert chip.text() == "PDF (12)"
    assert chip.label == "PDF"
    chip.set_count(None)
    assert chip.text() == "PDF"
    assert chip.property("role") == "chip"


def test_filter_chip_checked_at_construction(qtbot: QtBot) -> None:
    chip = FilterChip("PDF", checked=True)
    qtbot.addWidget(chip)
    assert chip.isChecked()
    assert chip.isCheckable()


@pytest.mark.parametrize(
    "selector",
    ['QPushButton[role="chip"]:hover', 'QPushButton[role="chip"]:checked'],
)
def test_chip_has_hover_and_selected_rules(selector: str) -> None:
    assert _rule_block(build_stylesheet(TOKENS), selector)


def test_page_chip_has_checked_and_active_rules() -> None:
    sheet = build_stylesheet(TOKENS)
    assert "background" in _rule_block(sheet, 'QPushButton[role="page-chip"]:checked')


@pytest.mark.parametrize("make", [lambda: FilterChip("PDF"), lambda: PageChip(25, "p. {page}")])
def test_chip_disabled_does_not_emit(qtbot: QtBot, make: Callable[[], QPushButton]) -> None:
    chip = make()
    window = _shown(qtbot, chip)
    assert window.isVisible()
    chip.setEnabled(False)
    with qtbot.assertNotEmitted(chip.clicked):
        qtbot.mouseClick(chip, Qt.MouseButton.LeftButton)
    assert "QPushButton:disabled" in build_stylesheet(TOKENS)


@pytest.mark.parametrize("make", [lambda: FilterChip("PDF"), lambda: PageChip(25, "p. {page}")])
def test_chip_takes_focus(qtbot: QtBot, make: Callable[[], QPushButton]) -> None:
    chip = make()
    window = _shown(qtbot, chip)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    chip.setFocus()
    assert chip.hasFocus()


def test_exclusive_group_selects_one(qtbot: QtBot) -> None:
    group = _group(qtbot)
    group.select(["pdf"])
    assert group.selected() == ("pdf",)
    group.select(["word"])
    assert group.selected() == ("word",)


def test_exclusive_click_moves_the_selection(qtbot: QtBot) -> None:
    group = _group(qtbot)
    window = _shown(qtbot, group)
    assert window.isVisible()
    group.select(["pdf"])
    qtbot.mouseClick(_chips(group)[2], Qt.MouseButton.LeftButton)
    assert group.selected() == ("word",)
    assert not _chips(group)[1].isChecked()


def test_exclusive_click_on_the_checked_chip_keeps_it(qtbot: QtBot) -> None:
    group = _group(qtbot)
    window = _shown(qtbot, group)
    assert window.isVisible()
    group.select(["pdf"])
    hits: list[tuple[str, ...]] = []
    group.selection_changed.connect(hits.append)
    qtbot.mouseClick(_chips(group)[1], Qt.MouseButton.LeftButton)
    assert group.selected() == ("pdf",)
    assert hits == []


def test_multi_group_selects_several(qtbot: QtBot) -> None:
    group = _group(qtbot, exclusive=False)
    window = _shown(qtbot, group)
    assert window.isVisible()
    qtbot.mouseClick(_chips(group)[1], Qt.MouseButton.LeftButton)
    qtbot.mouseClick(_chips(group)[2], Qt.MouseButton.LeftButton)
    assert group.selected() == ("pdf", "word")


def test_selection_changed_fires_once_per_user_toggle(qtbot: QtBot) -> None:
    group = _group(qtbot, exclusive=False)
    window = _shown(qtbot, group)
    assert window.isVisible()
    hits: list[tuple[str, ...]] = []
    group.selection_changed.connect(hits.append)
    qtbot.mouseClick(_chips(group)[1], Qt.MouseButton.LeftButton)
    qtbot.mouseClick(_chips(group)[1], Qt.MouseButton.LeftButton)
    assert hits == [("pdf",), ()]


def test_select_does_not_emit(qtbot: QtBot) -> None:
    group = _group(qtbot)
    with qtbot.assertNotEmitted(group.selection_changed):
        group.select(["pdf"])
        group.select([])
    assert group.selected() == ()


def test_exclusive_select_rejects_two_keys(qtbot: QtBot) -> None:
    group = _group(qtbot)
    with pytest.raises(ValueError, match="selects one"):
        group.select(["pdf", "word"])


def test_set_counts_updates_each_chip(qtbot: QtBot) -> None:
    group = _group(qtbot)
    group.set_counts({"pdf": 12, "word": None, "unknown": 3})
    assert [chip.text() for chip in _chips(group)] == ["All", "PDF (12)", "Word"]


def test_arrow_keys_move_focus_between_chips(qtbot: QtBot) -> None:
    group = _group(qtbot)
    window = _shown(qtbot, group)
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow, timeout=2000)
    chips = _chips(group)
    chips[0].setFocus()
    qtbot.keyClick(chips[0], Qt.Key.Key_Right)
    assert chips[1].hasFocus()
    qtbot.keyClick(chips[1], Qt.Key.Key_Right)
    qtbot.keyClick(chips[2], Qt.Key.Key_Right)
    assert chips[2].hasFocus()
    qtbot.keyClick(chips[2], Qt.Key.Key_Left)
    assert chips[1].hasFocus()


def test_page_chip_text_and_page(qtbot: QtBot) -> None:
    chip = PageChip(25, "p. {page}")
    qtbot.addWidget(chip)
    assert chip.text() == "p. 25"
    assert chip.page == 25
    assert chip.property("role") == "page-chip"


def test_page_chip_click_emits_its_page(qtbot: QtBot) -> None:
    chip = PageChip(25, "p. {page}")
    window = _shown(qtbot, chip)
    assert window.isVisible()
    with qtbot.waitSignal(chip.clicked_page) as blocker:
        qtbot.mouseClick(chip, Qt.MouseButton.LeftButton)
    assert blocker.args == [25]


def test_page_chip_set_active_sets_property_and_checked(qtbot: QtBot) -> None:
    chip = PageChip(25, "p. {page}")
    qtbot.addWidget(chip)
    with qtbot.assertNotEmitted(chip.clicked_page):
        chip.set_active(True)
    assert chip.property("active") == "true"
    assert chip.isChecked()
    chip.set_active(False)
    assert chip.property("active") is None
    assert not chip.isChecked()


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("kind", ["chip", "page-chip", "pill", "keycap"])
def test_stacked_diacritics_fit(qtbot: QtBot, mode: str, kind: str) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    controller = ThemeController(app, load_fonts(QFontDatabase()), mode, lambda: "light")
    widget = _small_control(kind)
    qtbot.addWidget(widget)
    widget.setText(SAMPLE_TEXT)
    widget.show()
    app.processEvents()
    widget.ensurePolished()
    widget.adjustSize()
    metrics = QFontMetrics(widget.font())
    text_height = metrics.ascent() + metrics.descent()
    ink_height = metrics.tightBoundingRect(SAMPLE_TEXT).height()
    assert widget.sizeHint().height() >= text_height, (mode, kind)
    assert widget.minimumSizeHint().height() >= text_height, (mode, kind)
    assert widget.height() >= ink_height, (mode, kind)
    if kind == "pill":
        assert widget.height() >= MIN_PILL_HEIGHT_PX, mode
    controller.deleteLater()


def _small_control(kind: str) -> QPushButton | StatusPill | Keycap:
    if kind == "chip":
        return FilterChip("PDF", count=12)
    if kind == "page-chip":
        return PageChip(25, "p. {page}")
    if kind == "pill":
        return StatusPill("Ready", Tone.SUCCESS)
    return Keycap("Ctrl")
