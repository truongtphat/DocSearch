"""Qt adapter of the result list (M5-T03): ``QAbstractListModel`` plus a painting delegate.

The model reports ``ResultModel.total`` rows at once, so the scroll bar is right from the start.
Pages load when a row is painted (``hit_at``), never all at once. Rows have one fixed height
(``setUniformItemSizes`` on the view). The delegate draws a file-type badge, the file name, a
"Not fully read yet" tag for files that still wait for OCR, the folder and unit in muted text,
and the snippet with the matched words in bold. Colours come from the design tokens (M8-T05).
No web view is used.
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

from docsearch.domain.enums import FileKind
from docsearch.domain.models import SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.viewmodels.result_model import ResultChange, ResultModel

ROW_HEIGHT = 72
PADDING_X = 8
PADDING_Y = 6
BADGE_WIDTH = 36
BADGE_HEIGHT = 20
BADGE_RADIUS = 4
BADGE_GAP = 12
TAG_GAP = 8
SELECTION_BAR_PX = 3
TAG_COLOR = qcolor(TOKENS.warning)
FOLDER_COLOR = qcolor(TOKENS.muted)
TEXT_COLOR = qcolor(TOKENS.text)
SELECTION_COLOR = qcolor(TOKENS.selection)
BAR_COLOR = qcolor(TOKENS.primary)
BADGE_INK = qcolor(TOKENS.primary_text)

# Catalog key of the badge text and the token colour of its background, per file kind.
_BADGES: dict[FileKind, tuple[str, str]] = {
    FileKind.PDF: ("kind.badge_pdf", TOKENS.badge_pdf),
    FileKind.DOCX: ("kind.badge_docx", TOKENS.badge_word),
    FileKind.DOC: ("kind.badge_doc", TOKENS.badge_word),
    FileKind.XLSX: ("kind.badge_xlsx", TOKENS.badge_excel),
    FileKind.UNKNOWN: ("kind.badge_unknown", TOKENS.badge_other),
}


def badge_for(kind: FileKind) -> tuple[str, str]:
    """The catalog key of the badge text and the token colour (``#RRGGBB``) for ``kind``."""
    return _BADGES[kind]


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
        if bool(option.state & QStyle.StateFlag.State_Selected):
            painter.fillRect(rect, SELECTION_COLOR)
            painter.fillRect(
                QRect(rect.left(), rect.top(), SELECTION_BAR_PX, rect.height()), BAR_COLOR
            )
        hit = self._model.hit_at(index.row())
        if hit is None:
            return
        painter.setClipRect(rect)
        styles = _RowStyles.of(option.font)
        left = self._draw_badge(painter, styles, rect, hit.kind)
        area = QRect(
            left,
            rect.top() + PADDING_Y,
            rect.right() - PADDING_X - left,
            rect.height() - 2 * PADDING_Y,
        )
        self._draw_title(painter, styles, area, hit)
        self._draw_text(painter, styles.muted, area, 1, self._folder_and_unit(hit))
        self._draw_snippet(painter, styles, area, hit)

    def _draw_badge(
        self, painter: QPainter, styles: _RowStyles, rect: QRect, kind: FileKind
    ) -> int:
        """The rounded file-type badge on the left; returns the x where the text starts."""
        key, colour = badge_for(kind)
        box = QRect(
            rect.left() + PADDING_X,
            rect.top() + (rect.height() - BADGE_HEIGHT) // 2,
            BADGE_WIDTH,
            BADGE_HEIGHT,
        )
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor(colour))
        painter.drawRoundedRect(box, BADGE_RADIUS, BADGE_RADIUS)
        painter.setFont(styles.bold.font)
        painter.setPen(BADGE_INK)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, self._catalog.t(key))
        return box.right() + BADGE_GAP

    def _folder_and_unit(self, hit: SearchHit) -> str:
        unit = self._catalog.t(
            "row.unit", label=self._catalog.t(f"unit.{hit.unit_label}"), number=hit.unit_number
        )
        return self._catalog.t("row.folder_unit", folder=str(hit.file_path.parent), unit=unit)

    def _draw_title(
        self, painter: QPainter, styles: _RowStyles, area: QRect, hit: SearchHit
    ) -> None:
        """The file name in bold; the OCR tag, when there is one, right-aligned on the same line."""
        bold = styles.bold
        metrics = QFontMetrics(bold.font)
        tag = self._catalog.t("bucket.ocr_pending") if hit.needs_ocr else ""
        tag_room = metrics.horizontalAdvance(tag) + TAG_GAP if tag else 0
        name = metrics.elidedText(
            hit.file_path.name, Qt.TextElideMode.ElideRight, max(0, area.width() - tag_room)
        )
        self._draw_at(painter, bold, area.left(), area.top(), name)
        if tag:
            width = metrics.horizontalAdvance(tag)
            self._draw_at(
                painter, _Style(bold.font, TAG_COLOR), area.right() - width, area.top(), tag
            )

    def _draw_snippet(
        self, painter: QPainter, styles: _RowStyles, area: QRect, hit: SearchHit
    ) -> None:
        """The snippet on line 3, matched words in bold; the last piece is elided at the edge."""
        y = area.top() + 2 * _line_height(styles.plain.font)
        x = area.left()
        for piece, matched in _snippet_pieces(hit):
            style = styles.bold if matched else styles.plain
            room = area.right() - x
            if room <= 0:
                return
            metrics = QFontMetrics(style.font)
            if metrics.horizontalAdvance(piece) > room:
                shown = metrics.elidedText(piece, Qt.TextElideMode.ElideRight, room)
                self._draw_at(painter, style, x, y, shown)
                return
            x = self._draw_at(painter, style, x, y, piece)

    def _draw_text(
        self, painter: QPainter, style: _Style, area: QRect, line: int, text: str
    ) -> None:
        """One line of plain text in ``area``, elided at its right edge."""
        y = area.top() + line * _line_height(style.font)
        text = QFontMetrics(style.font).elidedText(text, Qt.TextElideMode.ElideRight, area.width())
        self._draw_at(painter, style, area.left(), y, text)

    def _draw_at(self, painter: QPainter, style: _Style, x: int, y: int, text: str) -> int:
        """Draw ``text`` with its top at ``y``; returns the x where the next text starts."""
        metrics = QFontMetrics(style.font)
        painter.setFont(style.font)
        painter.setPen(style.color)
        painter.drawText(x, y + metrics.ascent(), text)
        return x + metrics.horizontalAdvance(text)


def _snippet_pieces(hit: SearchHit) -> list[tuple[str, bool]]:
    """The snippet cut at its highlights: ``(text, is_matched)`` pieces in reading order."""
    pieces: list[tuple[str, bool]] = []
    cursor = 0
    for start, end in sorted(hit.highlights):
        pieces.append((hit.snippet[cursor:start], False))
        pieces.append((hit.snippet[start:end], True))
        cursor = end
    pieces.append((hit.snippet[cursor:], False))
    return pieces


class _Style(NamedTuple):
    """Font and ink of one piece of text."""

    font: QFont
    color: QColor

    def with_bold(self, bold: bool) -> _Style:
        """The same style, bold or regular."""
        chosen = QFont(self.font)
        chosen.setBold(bold)
        return _Style(chosen, self.color)


class _RowStyles(NamedTuple):
    """The three text styles of a row; their fonts are built once per paint call."""

    plain: _Style
    bold: _Style
    muted: _Style

    @staticmethod
    def of(font: QFont) -> _RowStyles:
        """The styles for a row drawn in ``font``."""
        plain = _Style(font, TEXT_COLOR).with_bold(False)
        return _RowStyles(plain, plain.with_bold(True), _Style(font, FOLDER_COLOR))


def _line_height(font: QFont) -> int:
    return QFontMetrics(font).height() + 2
