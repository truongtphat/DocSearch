"""The preview page is rendered at the size it is shown at, and scaled smoothly."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QGraphicsScene
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.gui.viewmodels.preview_vm import (
    PREVIEW_MAX_WIDTH_PX,
    PREVIEW_WIDTH_PX,
    PreviewViewModel,
)
from docsearch.gui.widgets.page_view import PageView
from docsearch.gui.widgets.preview import PreviewWidget
from docsearch.services.preview import PagePreview
from tests.gui.search_fakes import english_catalog, sync_runner

pytestmark = pytest.mark.gui


class WidthService:
    """Records the width of every render."""

    def __init__(self) -> None:
        self.widths: list[int] = []

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 0
    ) -> PagePreview:
        self.widths.append(width_px)
        return PagePreview(image_png=None, text="hop", highlights=(), match_count=0, unit_count=1)

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return (1,)

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _hit() -> SearchHit:
    return SearchHit(
        file_path=Path("Contracts/sample-1.pdf"),
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=1,
        snippet="hop",
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


@pytest.mark.parametrize(
    ("view", "rendered"),
    [
        (1045, 1045),
        (700, 1400),  # a narrow view: twice its size, shown at half
        (300, PREVIEW_WIDTH_PX),  # not laid out yet
        (5000, PREVIEW_MAX_WIDTH_PX),
    ],
)
def test_a_page_is_rendered_at_the_width_of_the_view_within_limits(
    view: int, rendered: int
) -> None:
    service = WidthService()
    vm = PreviewViewModel(service=service, runner=sync_runner)
    vm.use_view_width(lambda: view)
    vm.show(_hit(), "hop")
    assert service.widths == [rendered]


def test_the_view_width_is_read_again_for_every_page(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A window moved to a screen with another scale: the next page follows it."""
    service = WidthService()
    vm = PreviewViewModel(service=service, runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    for ratio in (1.5, 2.0):
        monkeypatch.setattr(PageView, "devicePixelRatioF", lambda _self, ratio=ratio: ratio)
        monkeypatch.setattr(widget._page.viewport(), "width", lambda: 700)
        vm.show(_hit(), "hop")
    bar = widget._page.verticalScrollBar().sizeHint().width()  # room is kept for it
    assert service.widths == [round((700 - bar) * 1.5), (700 - bar) * 2]


def test_the_page_is_scaled_smoothly(qtbot: QtBot) -> None:
    view = PageView(QGraphicsScene())
    qtbot.addWidget(view)
    assert view.renderHints() & QPainter.RenderHint.SmoothPixmapTransform


class StripeService(WidthService):
    """A page of one-pixel black and white rows: scaling greys, drops or doubles some.

    ``stripe`` is the height of a row: 2 for a page that is shown at half its size.
    """

    def __init__(self, shape: float, stripe: int = 1) -> None:
        super().__init__()
        self._shape = shape
        self._stripe = stripe

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 0
    ) -> PagePreview:
        self.widths.append(width_px)
        image = QImage(width_px, round(width_px * self._shape), QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        for row in range(0, image.height(), 2 * self._stripe):
            painter.fillRect(0, row, width_px, self._stripe, Qt.GlobalColor.black)
        painter.end()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")  # type: ignore[call-overload]
        return PagePreview(
            image_png=buffer.data().data(),
            text=None,
            highlights=(),
            match_count=0,
            unit_count=1,
        )


@pytest.mark.parametrize("shape", [1.41, 0.3], ids=["with a scroll bar", "without one"])
@pytest.mark.parametrize(("pixels", "stripe"), [(1100, 1), (700, 2)], ids=["wide", "narrow"])
def test_every_page_is_drawn_pixel_for_pixel(
    qtbot: QtBot, shape: float, pixels: int, stripe: int
) -> None:
    """The first page too: its scroll bar appears only after it was rendered.

    The narrow case is for 100 % scaling: the toolbar keeps the window wider at more than that.
    """
    vm = PreviewViewModel(service=StripeService(shape, stripe), runner=sync_runner)
    widget = PreviewWidget(vm, english_catalog())
    qtbot.addWidget(widget)
    widget.resize(round(pixels / widget.devicePixelRatioF()), 700)
    widget.show()
    for _page in range(2):
        vm.show(_hit(), "hop")
        QApplication.processEvents()
        view = widget._page.viewport()
        shot = view.grab().toImage()
        rows = range(shot.height() // 10, shot.height() * 9 // 10)
        if shape < 1:  # the short page sits in the middle of the view
            rows = range(shot.height() // 2 - 40, shot.height() // 2 + 40)
        shades = [shot.pixelColor(shot.width() // 2, row).lightness() for row in rows]
        assert set(shades) == {0, 255}
        assert all(above != below for above, below in pairwise(shades)), "a row was lost"
