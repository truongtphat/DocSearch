"""Painting of the grouped result rows (M8-T12, cards since M14-T10): a file row and a sub-row.
Qt drawing only.

A file row is a card: the badge, the bold name with the OCR tag, the summary ("Found 3 pages") on
the right, the short folder name, the page chips, the best snippet and an arrow (right when
collapsed, down when expanded, drawn as a triangle). A sub-row is indented and shows its unit and
snippet. The text comes from the catalog; the colours from the design tokens.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPolygonF

from docsearch.domain.enums import TextSource
from docsearch.domain.folder_label import FolderLabel, full_path_label
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.card_paint import (
    CatalogChipMetrics,
    active_unit_of,
    card_chips,
    draw_chips,
    summary_text,
)
from docsearch.gui.widgets.chip_layout import ActiveUnit
from docsearch.gui.widgets.row_paint import (
    ARROW_ZONE_PX,
    PADDING_X,
    PADDING_Y,
    TAG_GAP,
    RowStyles,
    TextStyle,
    draw_badge,
    draw_snippet,
    draw_text_at,
    draw_text_left_of,
    elide,
    line_height,
    tag_colour,
    unit_text,
)

ARROW_SIZE_PX = 8
SUB_INDENT_PX = 28
SUB_GAP_PX = 8


class GroupedRowPainter:
    """Draws the file rows (cards since M14-T10) and the sub-rows of the grouped list."""

    def __init__(
        self, catalog: Catalog, labeler: Callable[[Path], FolderLabel] | None = None
    ) -> None:
        self._catalog = catalog
        # The folder of a row is shown relative to its watched folder (M14-T09).
        self._label: Callable[[Path], FolderLabel] = labeler or full_path_label

    def paint_file(
        self,
        painter: QPainter,
        styles: RowStyles,
        rect: QRect,
        hit: SearchHit,
        group: FileGroup,
        *,
        expanded: bool,
        active: ActiveUnit | None = None,
    ) -> None:
        """A card: name and summary, folder, page chips, the best snippet, the arrow."""
        left = draw_badge(painter, styles, rect, hit.kind, self._catalog)
        right = rect.right() - ARROW_ZONE_PX
        area = QRect(left, rect.top() + PADDING_Y, right - left, rect.height() - 2 * PADDING_Y)
        head_right = self._draw_summary(painter, styles, area, group)
        if hit.needs_ocr:
            tag = self._catalog.t("bucket.ocr_pending")
            head_right = draw_text_left_of(
                painter, TextStyle(styles.bold.font, tag_colour()), head_right, area.top(), tag
            )
            head_right -= TAG_GAP
        name = elide(styles.bold.font, hit.file_path.name, head_right - area.left())
        draw_text_at(painter, styles.bold, area.left(), area.top(), name)
        self._draw_folder(painter, styles, area, hit, group)
        self._draw_chips(painter, styles, rect, group, active)
        draw_snippet(
            painter,
            styles,
            hit,
            x=area.left(),
            y=area.top() + 3 * line_height(styles.plain.font),
            right=area.right(),
        )
        self._draw_arrow(painter, rect, expanded)

    def paint_sub(self, painter: QPainter, styles: RowStyles, rect: QRect, hit: SearchHit) -> None:
        """A sub-row: the unit in muted text, then the snippet on the same line."""
        unit = unit_text(self._catalog, hit)
        top = rect.top() + (rect.height() - line_height(styles.plain.font)) // 2
        x = draw_text_at(painter, styles.muted, rect.left() + SUB_INDENT_PX, top, unit)
        draw_snippet(painter, styles, hit, x=x + SUB_GAP_PX, y=top, right=rect.right() - PADDING_X)

    def _draw_summary(
        self, painter: QPainter, styles: RowStyles, area: QRect, group: FileGroup
    ) -> int:
        """``Found 3 pages``, right-aligned on the first line; returns its left x."""
        text = summary_text(self._catalog, group)
        return draw_text_left_of(painter, styles.muted, area.right(), area.top(), text)

    def _draw_arrow(self, painter: QPainter, rect: QRect, expanded: bool) -> None:
        """A small triangle: right when collapsed, down when expanded (drawn, no glyph)."""
        cx = rect.right() - ARROW_ZONE_PX // 2 + 1
        cy = rect.center().y()
        half = ARROW_SIZE_PX / 2
        if expanded:
            points = [(cx - half, cy - half / 2), (cx + half, cy - half / 2), (cx, cy + half)]
        else:
            points = [(cx - half / 2, cy - half), (cx - half / 2, cy + half), (cx + half, cy)]
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor(TOKENS.muted))
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))

    def _draw_folder(
        self, painter: QPainter, styles: RowStyles, area: QRect, hit: SearchHit, group: FileGroup
    ) -> None:
        """The short folder name on line 2, and ``· OCR`` when the text came from OCR."""
        y = area.top() + line_height(styles.plain.font)
        muted = styles.muted
        suffix = self._catalog.t("row.ocr_source") if group.best.source is TextSource.OCR else ""
        suffix_width = QFontMetrics(muted.font).horizontalAdvance(suffix)
        folder = elide(
            muted.font, self._label(hit.file_path.parent).text, area.width() - suffix_width
        )
        x = draw_text_at(painter, muted, area.left(), y, folder)
        draw_text_at(painter, muted, x, y, suffix)

    def _draw_chips(
        self,
        painter: QPainter,
        styles: RowStyles,
        rect: QRect,
        group: FileGroup,
        active: ActiveUnit | None,
    ) -> None:
        """The page chips of the card; the chip of the unit shown in the preview is filled."""
        shown = active_unit_of(group, active)
        layout = card_chips(rect, styles.plain.font, group, self._catalog, shown)
        metrics = CatalogChipMetrics(self._catalog, styles.plain.font, group.best.unit_label)
        draw_chips(painter, styles, layout, metrics, shown)
