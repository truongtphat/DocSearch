"""The page canvas (M15-T26), offscreen: marks at their page fractions, the marked place in view,
the text matches selected, and ``clear``. The page is a synthetic PDF render (fictional text).
"""

from __future__ import annotations

from dataclasses import replace

import pymupdf
import pytest
from PySide6.QtWidgets import QPlainTextEdit
from pytestqt.qtbot import QtBot

from docsearch.domain.preview import Highlight
from docsearch.domain.search_explain import MatchKind
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.page_canvas import PageCanvas
from docsearch.services.preview import PagePreview

pytestmark = pytest.mark.gui

TOLERANCE_PX = 0.5
PAGE_WIDTH_PX = 300


def _png(height_px: int) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH_PX, height=height_px)
    return page.get_pixmap(dpi=72, alpha=False).tobytes("png")


def _page(highlights: tuple[Highlight, ...], height_px: int = 400) -> PagePreview:
    return PagePreview(
        image_png=_png(height_px),
        text=None,
        highlights=highlights,
        match_count=len(highlights),
        unit_count=1,
        highlight_kinds=tuple(MatchKind.EXACT for _ in highlights),
    )


def _text(spans: tuple[tuple[int, int], ...]) -> PagePreview:
    return PagePreview(
        image_png=None,
        text="Hợp đồng thuê nhà, hop dong cu.",
        highlights=(),
        match_count=len(spans),
        unit_count=1,
        text_spans=spans,
        span_kinds=tuple(MatchKind.EXACT for _ in spans),
    )


def _canvas(qtbot: QtBot) -> PageCanvas:
    canvas = PageCanvas()
    qtbot.addWidget(canvas)
    canvas.resize(320, 240)
    return canvas


def test_marks_sit_at_their_page_fractions(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show_preview(_page((Highlight(0.5, 0.25, 0.75, 0.5),)), 0)
    rect = canvas.highlight_items()[0].rect()
    assert abs(rect.x() - 150) <= TOLERANCE_PX
    assert abs(rect.y() - 100) <= TOLERANCE_PX
    assert abs(rect.width() - 75) <= TOLERANCE_PX
    assert abs(rect.height() - 100) <= TOLERANCE_PX


def test_the_current_mark_is_drawn_stronger_than_the_others(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    boxes = (Highlight(0.1, 0.1, 0.4, 0.15), Highlight(0.1, 0.3, 0.3, 0.35))
    canvas.show_preview(_page(boxes), 1)
    first, second = canvas.highlight_items()
    assert second.brush().color().getRgb() == TOKENS.current_rgba
    assert first.brush().color().getRgb() == TOKENS.highlight_rgba


def test_a_normalised_mark_has_its_own_colour(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    preview = replace(
        _page((Highlight(0.1, 0.1, 0.4, 0.15),)), highlight_kinds=(MatchKind.NORMALIZED,)
    )
    canvas.show_preview(preview, 1)
    fill = canvas.highlight_items()[0].brush().color()
    base = qcolor(TOKENS.highlight_normalized)
    assert (fill.red(), fill.green(), fill.blue()) == (base.red(), base.green(), base.blue())


def test_the_marked_place_is_scrolled_into_view(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show()
    qtbot.waitExposed(canvas)
    canvas.show_preview(_page((Highlight(0.9, 0.9, 0.95, 0.95),), height_px=3000), 0)
    view = canvas.views()[0]
    mark = canvas.highlight_items()[0]
    seen = view.mapFromScene(mark.sceneBoundingRect()).boundingRect()
    assert view.verticalScrollBar().value() > 0
    assert view.viewport().rect().intersects(seen)


def test_text_matches_are_selected_and_the_current_one_is_stronger(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show_preview(_text(((0, 4), (22, 25))), 1)
    editor = canvas.views()[1]
    assert isinstance(editor, QPlainTextEdit)
    selections = editor.extraSelections()
    assert len(selections) == 2
    assert selections[0].format.background().color().getRgb() == TOKENS.highlight_rgba
    assert selections[1].format.background().color().getRgb() == TOKENS.current_rgba


def test_the_caret_stands_at_the_current_match_without_a_selection(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show_preview(_text(((0, 4), (22, 25))), 1)
    editor = canvas.views()[1]
    assert isinstance(editor, QPlainTextEdit)
    caret = editor.textCursor()
    assert not caret.hasSelection()
    assert caret.position() == 22
    selections = editor.extraSelections()
    assert selections[1].format.background().color().getRgb() == TOKENS.current_rgba


def test_clear_empties_the_page_and_the_text(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show_preview(_page((Highlight(0.1, 0.1, 0.4, 0.15),)), 0)
    canvas.clear()
    assert canvas.highlight_items() == ()
    assert canvas.views()[0].scene().items() == []


def test_clear_empties_the_text_matches(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.show_preview(_text(((0, 4),)), 0)
    canvas.clear()
    editor = canvas.views()[1]
    assert isinstance(editor, QPlainTextEdit)
    assert editor.toPlainText() == ""
    assert editor.extraSelections() == []


def test_showing_a_cleared_preview_draws_it_again(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    preview = _page((Highlight(0.1, 0.1, 0.4, 0.15),))
    canvas.show_preview(preview, 0)
    canvas.show_preview(preview, 0)
    assert len(canvas.highlight_items()) == 1
    canvas.clear()
    canvas.show_preview(preview, 0)
    assert len(canvas.highlight_items()) == 1
