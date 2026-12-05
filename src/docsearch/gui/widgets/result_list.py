"""Qt adapter of the result list (M5-T03): ``QAbstractListModel`` plus a painting delegate.

The model reports ``ResultModel.total`` rows at once, so the scroll bar is right from the start.
Pages load when a row is painted (``hit_at``), never all at once. Rows have one fixed height
(``setUniformItemSizes`` on the view). The delegate draws the file name, the folder, the unit,
the snippet with the matched words in bold, and a "Not fully read yet" tag for files that still
wait for OCR. No web view is used.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from docsearch.domain.models import SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.viewmodels.result_model import ResultChange, ResultModel

ROW_HEIGHT = 64
PADDING = 8
TAG_COLOR = qcolor(TOKENS.warning)
FOLDER_COLOR = qcolor(TOKENS.muted)


class ResultListModel(QAbstractListModel):
    """Rows of a :class:`ResultModel`. Reads pages on demand; never loads them all."""

    def __init__(self, results: ResultModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._results = results
        self._unsubscribe = results.subscribe(self._on_change)

    def rowCount(  # noqa: N802 - Qt name
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """Number of hits; asking for it loads nothing."""
        if parent is not None and parent.isValid():
            return 0
        return self._results.row_count()

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        """The file name for accessibility; painting uses :class:`HitDelegate`."""
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        hit = self.hit_at(index.row())
        return None if hit is None else hit.file_path.name

    def hit_at(self, row: int) -> SearchHit | None:
        """The hit on ``row``; ``None`` while its page loads (the page is requested once)."""
        return self._results.hit_at(row)

    def canFetchMore(self, parent: QModelIndex | QPersistentModelIndex) -> bool:  # noqa: N802 - Qt name
        """Always False: the total is known, so the list never grows in steps."""
        return False

    def fetchMore(self, parent: QModelIndex | QPersistentModelIndex) -> None:  # noqa: N802 - Qt name
        """No-op: pages are loaded when rows are painted (see :meth:`hit_at`)."""

    def close(self) -> None:
        """Stop listening to the result model (the view is going away)."""
        self._unsubscribe()

    def _on_change(self, change: ResultChange) -> None:
        if change.reset:
            self.beginResetModel()
            self.endResetModel()
        elif len(change.rows) > 0:
            self.dataChanged.emit(self.index(change.rows.start), self.index(change.rows.stop - 1))


class HitDelegate(QStyledItemDelegate):
    """Paints one hit per row. Every visible text comes from the catalog."""

    def __init__(
        self, model: ResultListModel, catalog: Catalog, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._model = model
        self._catalog = catalog

    def sizeHint(  # noqa: N802 - Qt name
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Every row has the same height."""
        return QSize(option.rect.width(), ROW_HEIGHT)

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
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            painter.fillRect(rect, option.palette.highlight())
        hit = self._model.hit_at(index.row())
        if hit is None:
            return
        painter.setClipRect(rect)
        ink = (option.palette.highlightedText() if selected else option.palette.text()).color()
        inner = rect.adjusted(PADDING, PADDING // 2, -PADDING, -PADDING // 2)
        base = _Style(option.font, ink)
        self._draw_title(painter, base, inner, hit)
        self._draw_text(
            painter, _Style(option.font, FOLDER_COLOR), inner, 1, str(hit.file_path.parent)
        )
        self._draw_snippet(painter, base, inner, hit)

    def _draw_title(self, painter: QPainter, base: _Style, inner: QRect, hit: SearchHit) -> None:
        bold = base.with_bold(True)
        unit = self._catalog.t(
            "row.unit", label=self._catalog.t(f"unit.{hit.unit_label}"), number=hit.unit_number
        )
        self._draw_text(painter, bold, inner, 0, f"{hit.file_path.name}   {unit}")
        if hit.needs_ocr:
            tag = self._catalog.t("bucket.ocr_pending")
            width = QFontMetrics(bold.font).horizontalAdvance(tag)
            self._draw_at(
                painter, _Style(bold.font, TAG_COLOR), inner.right() - width, inner.top(), tag
            )

    def _draw_snippet(self, painter: QPainter, base: _Style, inner: QRect, hit: SearchHit) -> None:
        plain = base.with_bold(False)
        bold = base.with_bold(True)
        x = inner.left()
        y = inner.top() + 2 * _line_height(base.font)
        cursor = 0
        for start, end in sorted(hit.highlights):
            x = self._draw_at(painter, plain, x, y, hit.snippet[cursor:start])
            x = self._draw_at(painter, bold, x, y, hit.snippet[start:end])
            cursor = end
        self._draw_at(painter, plain, x, y, hit.snippet[cursor:])

    def _draw_text(
        self, painter: QPainter, style: _Style, inner: QRect, line: int, text: str
    ) -> None:
        y = inner.top() + line * _line_height(style.font)
        self._draw_at(painter, style, inner.left(), y, text)

    def _draw_at(self, painter: QPainter, style: _Style, x: int, y: int, text: str) -> int:
        """Draw ``text`` with its top at ``y``; returns the x where the next text starts."""
        metrics = QFontMetrics(style.font)
        painter.setFont(style.font)
        painter.setPen(style.color)
        painter.drawText(x, y + metrics.ascent(), text)
        return x + metrics.horizontalAdvance(text)


class _Style(NamedTuple):
    """Font and ink of one piece of text."""

    font: QFont
    color: QColor

    def with_bold(self, bold: bool) -> _Style:
        """The same style, bold or regular."""
        chosen = QFont(self.font)
        chosen.setBold(bold)
        return _Style(chosen, self.color)


def _line_height(font: QFont) -> int:
    return QFontMetrics(font).height() + 2
