"""Preview marks (M14-T11): colour per match kind from the tokens, the stronger current mark, and
the kinds of a real synthetic PDF and Word file on the widget.

The PDF and the Word file are synthetic (fictional words, generated files). The page text is
never logged.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsScene, QPlainTextEdit
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.preview import Highlight
from docsearch.domain.search_explain import MatchKind
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.extractors.docx import DocxExtractor
from docsearch.gui.theme import LIGHT_TOKENS, TOKENS, active_tokens, set_active_tokens
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.gui.widgets.preview_marks import (
    CURRENT_BORDER_PX,
    PLAIN_BORDER_PX,
    MarkStyle,
    add_rect,
    kind_at,
    mark_brush,
    mark_colours,
    mark_format,
    mark_pen,
)
from docsearch.index.migrate import open_migrated_index
from docsearch.services.preview import PagePreview, PreviewService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch_testkit.docx_gen import generate_docx_set
from tests.gui.search_fakes import english_catalog, sync_runner
from tests.preview_fixtures import make_text_pdf
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

pytestmark = pytest.mark.gui

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
PAGES = [["Hợp đồng thuê nhà"], ["không có từ cần tìm"], ["hop dong hopper"]]
ALL_STYLES = [
    (MatchKind.EXACT, False),
    (MatchKind.EXACT, True),
    (MatchKind.NORMALIZED, False),
    (MatchKind.NORMALIZED, True),
]


@pytest.fixture
def restored_tokens() -> Iterator[None]:
    previous = active_tokens()
    yield
    set_active_tokens(previous)


def _style(kind: MatchKind, current: bool) -> MarkStyle:
    return mark_colours(kind, current)


def test_the_four_marks_are_distinct() -> None:
    styles = {(kind, current): _style(kind, current) for kind, current in ALL_STYLES}
    assert len(set(styles.values())) == 4


def test_exact_marks_take_the_amber_tokens() -> None:
    plain = _style(MatchKind.EXACT, False)
    assert plain.fill_rgba == TOKENS.highlight_rgba
    assert plain.border_hex == TOKENS.highlight_exact_border
    assert _style(MatchKind.EXACT, True).fill_rgba == TOKENS.current_rgba


def test_normalized_marks_take_the_blue_token_with_the_overlay_alpha() -> None:
    base = QColor(TOKENS.highlight_normalized)
    plain = _style(MatchKind.NORMALIZED, False)
    assert plain.fill_rgba == (base.red(), base.green(), base.blue(), TOKENS.highlight_rgba[3])
    assert plain.border_hex == TOKENS.highlight_normalized_border
    assert _style(MatchKind.NORMALIZED, True).fill_rgba[3] == TOKENS.current_rgba[3]


def test_the_current_mark_has_a_two_pixel_border_and_a_stronger_fill() -> None:
    for kind in MatchKind:
        current = _style(kind, True)
        plain = _style(kind, False)
        assert current.border_px == CURRENT_BORDER_PX == 2
        assert plain.border_px == PLAIN_BORDER_PX == 1
        assert current.fill_rgba[3] > plain.fill_rgba[3]


def test_a_missing_kind_is_drawn_as_exact() -> None:
    assert kind_at((), 0) == MatchKind.EXACT
    assert kind_at((MatchKind.NORMALIZED,), 1) == MatchKind.EXACT
    assert kind_at((MatchKind.NORMALIZED,), 0) == MatchKind.NORMALIZED
    assert mark_colours(kind_at((), 0), False) == _style(MatchKind.EXACT, False)


def test_colours_are_read_from_the_active_theme(restored_tokens: None) -> None:
    set_active_tokens(replace(LIGHT_TOKENS, highlight_normalized_border="#000001"))
    assert _style(MatchKind.NORMALIZED, False).border_hex == "#000001"


def test_the_pen_is_cosmetic_and_as_wide_as_the_mark(qtbot: QtBot) -> None:
    pen = mark_pen(_style(MatchKind.EXACT, True))
    assert pen.isCosmetic()
    assert pen.widthF() == CURRENT_BORDER_PX


def test_rectangle_and_text_format_carry_the_mark_fill(qtbot: QtBot) -> None:
    style = _style(MatchKind.NORMALIZED, True)
    scene = QGraphicsScene()
    item = add_rect(scene, Highlight(0.1, 0.1, 0.5, 0.5), 200.0, 200.0)
    item.setBrush(mark_brush(style))
    assert item.brush().color().getRgb() == style.fill_rgba
    assert mark_format(style).background().color().getRgb() == style.fill_rgba


def _hit(path: Path, unit: int) -> SearchHit:
    return SearchHit(
        file_path=path,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=unit,
        snippet="hop",
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


class _RealService:
    """The real preview service with the index of the test folder (no Word, no network)."""

    def __init__(self, folder: Path) -> None:
        self.service = PreviewService(
            extractors=builtin_registry(),
            previewers=builtin_previewers(),
            normalizer=NORMALIZER,
            connect=lambda: open_migrated_index(folder / "index.db"),
            engine=None,
        )

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        return self.service.preview(file_path, unit_number, words)

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return self.service.matches_in_file(file_path, words)

    def needs_layout(self, file_path: Path) -> bool:
        return False


class _OneUnitService(_RealService):
    """The real preview of a file that is not in the index: its only matching unit is ``unit``."""

    def __init__(self, folder: Path, unit: int) -> None:
        super().__init__(folder)
        self._unit = unit

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return (self._unit,)


def _indexed_pdf(folder: Path) -> Path:
    pdf = make_text_pdf(folder / "hop_dong.pdf", PAGES)
    conn = open_index(folder)
    add_file(
        conn,
        pdf,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(number, "\n".join(lines)) for number, lines in enumerate(PAGES, 1)],
    )
    conn.close()
    return pdf


def test_pdf_marks_are_normalized_for_accentless_words(qtbot: QtBot, tmp_path: Path) -> None:
    pdf = _indexed_pdf(tmp_path)
    vm = PreviewViewModel(service=_RealService(tmp_path), runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    vm.show(_hit(pdf, 1), "hop dong")
    first, second = widget.highlight_items()
    assert first.brush().color().getRgb() == _style(MatchKind.NORMALIZED, True).fill_rgba
    assert second.brush().color().getRgb() == _style(MatchKind.NORMALIZED, False).fill_rgba
    assert first.pen().widthF() == CURRENT_BORDER_PX
    assert second.pen().widthF() == PLAIN_BORDER_PX


def test_pdf_page_with_the_typed_accents_has_exact_marks(qtbot: QtBot, tmp_path: Path) -> None:
    pdf = _indexed_pdf(tmp_path)
    vm = PreviewViewModel(service=_RealService(tmp_path), runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    vm.show(_hit(pdf, 1), "Hợp đồng")
    first, second = widget.highlight_items()
    assert first.brush().color().getRgb() == _style(MatchKind.EXACT, True).fill_rgba
    assert second.brush().color().getRgb() == _style(MatchKind.EXACT, False).fill_rgba


def test_match_navigation_moves_the_current_look_on_a_pdf(qtbot: QtBot, tmp_path: Path) -> None:
    pdf = _indexed_pdf(tmp_path)
    vm = PreviewViewModel(service=_RealService(tmp_path), runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    vm.show(_hit(pdf, 1), "hop dong")
    vm.next_match()
    first, second = widget.highlight_items()
    assert second.pen().widthF() == CURRENT_BORDER_PX
    assert second.brush().color().getRgb() == _style(MatchKind.NORMALIZED, True).fill_rgba
    assert first.pen().widthF() == PLAIN_BORDER_PX


def _word_pair(path: Path, unit: int) -> tuple[str, str]:
    """An accented word of the Word unit, and the same word without accents."""
    text = next(item.text for item in DocxExtractor().iter_pages(path) if item.number == unit)
    word = next(
        (
            match
            for match in (w.strip(".,") for w in (text or "").split())
            if NORMALIZER.normalize_for_search(match) != match.casefold() and len(match) >= 4
        ),
        None,
    )
    assert word is not None, "the generated Word file has no accented word"
    return word, NORMALIZER.normalize_for_search(word)


def test_word_text_marks_follow_the_kind_of_each_span(qtbot: QtBot, tmp_path: Path) -> None:
    path = generate_docx_set(tmp_path / "docx", count=1)[0]
    unit = next(item for item in DocxExtractor().iter_pages(path) if item.text).number
    word, folded = _word_pair(path, unit)
    vm = PreviewViewModel(service=_OneUnitService(tmp_path, unit), runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    vm.show(_hit(path, unit), folded)
    editor = widget.findChild(QPlainTextEdit)
    assert editor is not None
    selections = editor.extraSelections()
    assert selections, "the folded word must match the accented word"
    style = _style(MatchKind.NORMALIZED, True)
    assert selections[0].format.background().color().getRgb() == style.fill_rgba
    vm.show(_hit(path, unit), word)
    typed = widget.findChild(QPlainTextEdit).extraSelections()
    assert typed[0].format.background().color().getRgb() == _style(MatchKind.EXACT, True).fill_rgba
