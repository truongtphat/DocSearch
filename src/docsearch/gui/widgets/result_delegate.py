"""The delegate of the result list (M5-T03; grouped rows since M8-T12).

It paints one row of :class:`ResultListModel`: a hit in the ungrouped list, or a file row and
its sub-rows in the grouped list (painted by :class:`GroupedRowPainter`). A row whose page is
still loading is left blank. Every visible text comes from the catalog; colours from the tokens.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    QRect,
    QSize,
)
from PySide6.QtGui import QFont, QHelpEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
)

from docsearch.domain.folder_label import FolderLabel, full_path_label
from docsearch.domain.models import SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.card_paint import CatalogChipMetrics, card_chips, card_row_height
from docsearch.gui.widgets.chip_layout import ActiveUnit, chip_under
from docsearch.gui.widgets.grouped_delegate import GroupedRowPainter
from docsearch.gui.widgets.result_list import ResultListModel, RowKind
from docsearch.gui.widgets.row_paint import (
    PADDING_X,
    PADDING_Y,
    TAG_GAP,
    RowStyles,
    TextStyle,
    draw_badge,
    draw_line,
    draw_snippet,
    draw_text_at,
    draw_text_left_of,
    elide,
    modified_day,
    snippet_top,
    tag_colour,
    unit_text,
)

ROW_HEIGHT = 72
SUB_ROW_HEIGHT = 40
SELECTION_BAR_PX = 3


class HitDelegate(QStyledItemDelegate):
    """Paints one row of the result list. Sub-rows are shorter than the other rows."""

    def __init__(
        self,
        model: ResultListModel,
        catalog: Catalog,
        parent: QObject | None = None,
        *,
        labeler: Callable[[Path], FolderLabel] | None = None,
    ) -> None:
        super().__init__(parent)
        self._model = model
        self._catalog = catalog
        self._label: Callable[[Path], FolderLabel] = labeler or full_path_label
        self._grouped = GroupedRowPainter(catalog, self._label)
        # The page the preview shows; its chip is drawn filled (M14-T10).
        self._active: ActiveUnit | None = None

    def set_active(self, file_path: Path | None, unit: int | None) -> None:
        """The page the preview shows: its chip is filled. ``None`` when no page is shown."""
        self._active = None if file_path is None or unit is None else ActiveUnit(file_path, unit)

    def chip_at(
        self, index: QModelIndex | QPersistentModelIndex, rect: QRect, point: QPoint, font: QFont
    ) -> int | None:
        """The unit of the page chip under ``point`` in a file row drawn at ``rect``; else None.

        ``rect`` and ``point`` are in the same (viewport) coordinates. Loads no page beyond the row.
        """
        entry = self._model.entry_at(index.row())
        if entry is None or entry.kind is not RowKind.FILE or entry.group is None:
            return None
        return chip_under(card_chips(rect, font, entry.group, self._catalog, None), point)

    def helpEvent(  # noqa: N802 - Qt name
        self,
        event: QHelpEvent,
        view: QAbstractItemView,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        """The tooltip of a row is the full path of its folder (M14-T09)."""
        entry = self._model.entry_at(index.row()) if index.isValid() else None
        if event.type() != QEvent.Type.ToolTip or entry is None or entry.hit is None:
            return super().helpEvent(event, view, option, index)
        text = self._label(entry.hit.file_path.parent).full
        unit = self.chip_at(index, option.rect, event.pos(), option.font)
        if unit is not None:
            chip = CatalogChipMetrics(self._catalog, option.font, entry.hit.unit_label)
            text = f"{chip.chip_text(unit)}\n{text}"
        QToolTip.showText(event.globalPos(), text, view)
        return True

    def sizeHint(  # noqa: N802 - Qt name
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Sub-rows are shorter than the other rows. Loads no page."""
        kind = self._model.kind_at(index.row())
        if kind is RowKind.FILE:
            return QSize(option.rect.width(), card_row_height(option.font))
        height = SUB_ROW_HEIGHT if kind is RowKind.SUB else ROW_HEIGHT
        return QSize(option.rect.width(), height)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Draw one row; a row whose page is still loading is left blank."""
        painter.save()
        try:
            self._paint_row(painter, option, index)
        finally:
            painter.restore()

    def _paint_row(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        rect = option.rect
        if bool(option.state & QStyle.StateFlag.State_Selected):
            painter.fillRect(rect, qcolor(TOKENS.selection))
            painter.fillRect(
                QRect(rect.left(), rect.top(), SELECTION_BAR_PX, rect.height()),
                qcolor(TOKENS.primary),
            )
        entry = self._model.entry_at(index.row())
        if entry is None or entry.hit is None:
            return
        painter.setClipRect(rect)
        styles = RowStyles.of(option.font)
        if entry.kind is RowKind.SUB:
            self._grouped.paint_sub(painter, styles, rect, entry.hit)
        elif entry.kind is RowKind.FILE and entry.group is not None:
            self._grouped.paint_file(
                painter,
                styles,
                rect,
                entry.hit,
                entry.group,
                expanded=entry.expanded,
                active=self._active,
            )
        else:
            self._paint_hit(painter, styles, rect, entry.hit)

    def _paint_hit(self, painter: QPainter, styles: RowStyles, rect: QRect, hit: SearchHit) -> None:
        """A flat row: badge, name with the OCR tag, folder and unit, snippet.

        A hit with no snippet is a browsed file (M11-T13): folder and modified day instead.
        """
        left = draw_badge(painter, styles, rect, hit.kind, self._catalog)
        area = QRect(
            left,
            rect.top() + PADDING_Y,
            rect.right() - PADDING_X - left,
            rect.height() - 2 * PADDING_Y,
        )
        self._draw_title(painter, styles, area, hit)
        if hit.snippet == "":
            self._draw_browse_lines(painter, styles, area, hit)
            return
        draw_line(painter, styles.muted, area, 1, self._folder_and_unit(hit))
        draw_snippet(
            painter,
            styles,
            hit,
            x=area.left(),
            y=snippet_top(styles, area),
            right=area.right(),
        )

    def _draw_browse_lines(
        self, painter: QPainter, styles: RowStyles, area: QRect, hit: SearchHit
    ) -> None:
        """The folder, and the modified day when the file has one, of a browsed file."""
        draw_line(painter, styles.muted, area, 1, self._label(hit.file_path.parent).text)
        modified = modified_day(hit)
        if modified is not None:
            draw_line(
                painter, styles.muted, area, 2, self._catalog.t("row.modified", date=modified)
            )

    def _folder_and_unit(self, hit: SearchHit) -> str:
        unit = unit_text(self._catalog, hit)
        folder = self._label(hit.file_path.parent).text
        return self._catalog.t("row.folder_unit", folder=folder, unit=unit)

    def _draw_title(
        self, painter: QPainter, styles: RowStyles, area: QRect, hit: SearchHit
    ) -> None:
        """The file name in bold; the OCR tag, when there is one, right-aligned on the same line."""
        bold = styles.bold
        tag = self._catalog.t("bucket.ocr_pending") if hit.needs_ocr else ""
        right = area.right()
        if tag:
            right = draw_text_left_of(
                painter, TextStyle(bold.font, tag_colour()), right, area.top(), tag
            )
            right -= TAG_GAP
        name = elide(bold.font, hit.file_path.name, right - area.left())
        draw_text_at(painter, bold, area.left(), area.top(), name)
