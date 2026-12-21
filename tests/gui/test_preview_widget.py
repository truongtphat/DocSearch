"""Preview widget (M5-T04): one rectangle per highlight, fractions to pixels, buttons, text mode.

The page images are real PNG renders of a blank 300 x 400 point page at 72 dpi (300 x 400 px),
so a highlight fraction maps to an exact pixel rectangle. Paths are fictional.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pymupdf
import pytest
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.preview import Highlight
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import Runner
from docsearch.gui.widgets.preview import CURRENT_RGBA, HIGHLIGHT_RGBA, PreviewWidget
from docsearch.services.preview import PagePreview, PreviewMissingError
from tests.gui.search_fakes import DeferredRunner, english_catalog, sync_runner

pytestmark = pytest.mark.gui

FILE = Path("Contracts") / "hop-dong.pdf"
PAGE_PX = (300, 400)
TOLERANCE_PX = 0.5


def _png() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_PX[0], height=PAGE_PX[1])
    return page.get_pixmap(dpi=72, alpha=False).tobytes("png")


PNG = _png()


def _hit() -> SearchHit:
    return SearchHit(
        file_path=FILE,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=1,
        snippet="hop",
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


class FakeService:
    """Returns one fixed preview; can be told to raise instead."""

    def __init__(self, preview: PagePreview | None = None) -> None:
        self.preview_value = preview
        self.error: Exception | None = None

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        if self.error is not None:
            raise self.error
        assert self.preview_value is not None
        return self.preview_value

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return (1,)

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _page(boxes: Sequence[Highlight]) -> PagePreview:
    return PagePreview(
        image_png=PNG,
        text=None,
        highlights=tuple(boxes),
        match_count=len(boxes),
        unit_count=1,
    )


def _widget(
    qtbot: QtBot, service: FakeService, catalog: Catalog
) -> tuple[PreviewWidget, PreviewViewModel]:
    runner: Runner = sync_runner
    vm = PreviewViewModel(service=service, runner=runner)
    widget = PreviewWidget(vm, catalog)
    qtbot.addWidget(widget)
    widget.resize(600, 500)
    return widget, vm


def _button(widget: PreviewWidget, text: str) -> QPushButton:
    # M14-T11 fix round 3: the match buttons are glyphs; their tooltip starts with the words.
    for button in widget.findChildren(QPushButton):
        if button.text() == text or button.toolTip().startswith(text):
            return button
    raise AssertionError(f"no button labelled {text!r}")


def test_one_rectangle_per_highlight(qtbot: QtBot) -> None:
    boxes = [
        Highlight(0.1, 0.1, 0.4, 0.15),
        Highlight(0.1, 0.3, 0.3, 0.35),
        Highlight(0.5, 0.5, 0.9, 0.55),
    ]
    service = FakeService(_page(boxes))
    widget, vm = _widget(qtbot, service, english_catalog())
    vm.show(_hit(), "hop")
    assert len(widget.highlight_items()) == 3


def test_rectangles_follow_the_page_fractions(qtbot: QtBot) -> None:
    service = FakeService(_page([Highlight(0.5, 0.25, 0.75, 0.5)]))
    widget, vm = _widget(qtbot, service, english_catalog())
    vm.show(_hit(), "hop")
    rect = widget.highlight_items()[0].rect()
    assert abs(rect.x() - 150) <= TOLERANCE_PX
    assert abs(rect.y() - 100) <= TOLERANCE_PX
    assert abs(rect.width() - 75) <= TOLERANCE_PX
    assert abs(rect.height() - 100) <= TOLERANCE_PX


def test_next_button_moves_the_current_colour(qtbot: QtBot) -> None:
    service = FakeService(_page([Highlight(0.1, 0.1, 0.4, 0.15), Highlight(0.1, 0.3, 0.3, 0.35)]))
    catalog = english_catalog()
    widget, vm = _widget(qtbot, service, catalog)
    vm.show(_hit(), "hop")
    first, second = widget.highlight_items()
    assert first.brush().color().getRgb() == CURRENT_RGBA
    assert second.brush().color().getRgb() == HIGHLIGHT_RGBA
    _button(widget, catalog.t("preview.next")).click()
    assert vm.highlight_index == 1
    assert second.brush().color().getRgb() == CURRENT_RGBA
    assert first.brush().color().getRgb() == HIGHLIGHT_RGBA


def test_text_unit_shows_the_text_with_its_matches_selected(qtbot: QtBot) -> None:
    text = "Hợp đồng thuê nhà, hop dong cu."
    preview = PagePreview(
        image_png=None,
        text=text,
        highlights=(),
        match_count=2,
        unit_count=1,
        text_spans=((0, 4), (22, 25)),
    )
    widget, vm = _widget(qtbot, FakeService(preview), english_catalog())
    vm.show(_hit(), "hop")
    editor = widget.findChild(QPlainTextEdit)
    assert editor is not None
    assert editor.toPlainText() == text
    assert len(editor.extraSelections()) == 2


def test_missing_file_shows_its_message(qtbot: QtBot) -> None:
    service = FakeService()
    service.error = PreviewMissingError("gone", path=FILE)
    catalog = english_catalog()
    widget, vm = _widget(qtbot, service, catalog)
    vm.show(_hit(), "hop")
    texts = {label.text() for label in widget.findChildren(QLabel)}
    assert catalog.t("error.preview_missing") in texts


def test_next_moves_the_current_text_match(qtbot: QtBot) -> None:
    catalog = english_catalog()
    preview = PagePreview(
        image_png=None,
        text="hop dong va hop dong",
        highlights=(),
        match_count=2,
        unit_count=1,
        text_spans=((0, 3), (13, 16)),
    )
    widget, vm = _widget(qtbot, FakeService(preview), catalog)
    vm.show(_hit(), "hop")
    editor = widget.findChild(QPlainTextEdit)
    assert editor is not None
    first, second = editor.extraSelections()
    assert first.format.background().color().getRgb() == CURRENT_RGBA
    assert second.format.background().color().getRgb() == HIGHLIGHT_RGBA
    _button(widget, catalog.t("preview.next")).click()
    first, second = editor.extraSelections()
    assert first.format.background().color().getRgb() == HIGHLIGHT_RGBA
    assert second.format.background().color().getRgb() == CURRENT_RGBA


class _LayoutService(FakeService):
    """Reports that a Word file has no cached layout yet, so the preparing state is shown."""

    def needs_layout(self, file_path: Path) -> bool:
        return True


def test_layout_page_label_replaces_the_section_label(qtbot: QtBot) -> None:
    preview = replace(_page([Highlight(0.1, 0.1, 0.4, 0.15)]), layout_page=2, layout_page_count=3)
    widget, vm = _widget(qtbot, FakeService(preview), english_catalog())
    vm.show(_hit(), "hop")
    texts = {label.text() for label in widget.findChildren(QLabel)}
    assert "Page 2 of 3" in texts
    assert not any(text.startswith("Page 1 of") for text in texts)


def test_layout_note_is_shown_when_word_could_not_lay_the_file_out(qtbot: QtBot) -> None:
    preview = replace(_page([]), image_png=None, text="synthetic", layout_note=True)
    widget, vm = _widget(qtbot, FakeService(preview), english_catalog())
    vm.show(_hit(), "hop")
    texts = {label.text() for label in widget.findChildren(QLabel)}
    assert english_catalog().t("preview.layout_unavailable") in texts
    assert "preview.layout_unavailable" not in texts


def test_preparing_message_shows_while_word_makes_the_layout(qtbot: QtBot) -> None:
    runner = DeferredRunner()
    vm = PreviewViewModel(service=_LayoutService(_page([])), runner=runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    vm.show(_hit(), "hop")
    texts = {label.text() for label in widget.findChildren(QLabel)}
    preparing = english_catalog().t("preview.preparing_layout")
    assert preparing in texts
    runner.run_at(0)
    texts = {label.text() for label in widget.findChildren(QLabel)}
    assert preparing not in texts
