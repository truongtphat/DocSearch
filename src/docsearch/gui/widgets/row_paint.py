"""Text helpers shared by the result-row painters (M8-T12). Qt drawing only; no view state.

Colours come from the design tokens. The styles are built once per paint call from the font of
the row, so a row costs no font lookups beyond its own text.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import NamedTuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter

from docsearch.domain.enums import FileKind
from docsearch.domain.models import SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor

PADDING_X = 8
PADDING_Y = 6
# Width of the arrow area at the right end of a file row (the arrow sits in its middle).
ARROW_ZONE_PX = 28
TAG_GAP = 8
BADGE_WIDTH = 36
BADGE_HEIGHT = 20
BADGE_RADIUS = 4
BADGE_GAP = 12
# Catalog key of the badge text and the token colour of its background, per file kind. The colours
# are read through ``TOKENS`` at each call, so they follow the active theme.
_BADGES: dict[FileKind, tuple[str, Callable[[], str]]] = {
    FileKind.PDF: ("kind.badge_pdf", lambda: TOKENS.badge_pdf),
    FileKind.DOCX: ("kind.badge_docx", lambda: TOKENS.badge_word),
    FileKind.DOC: ("kind.badge_doc", lambda: TOKENS.badge_word),
    FileKind.XLSX: ("kind.badge_xlsx", lambda: TOKENS.badge_excel),
    FileKind.EINVOICE: ("kind.badge_einvoice", lambda: TOKENS.badge_other),
    FileKind.OTHER_XML: ("kind.badge_other_xml", lambda: TOKENS.badge_other),
    FileKind.UNKNOWN: ("kind.badge_unknown", lambda: TOKENS.badge_other),
}


def text_colour() -> QColor:
    """The ink of body text, read from the active theme at each call."""
    return qcolor(TOKENS.text)


def folder_colour() -> QColor:
    """The ink of folder and secondary text."""
    return qcolor(TOKENS.muted)


def tag_colour() -> QColor:
    """The ink of a tag such as "Các mục" (warning token)."""
    return qcolor(TOKENS.warning)


def badge_ink() -> QColor:
    """The ink of the text inside a file-type badge."""
    return qcolor(TOKENS.primary_text)


def __getattr__(name: str) -> QColor:
    """``TAG_COLOR`` is kept for old imports: the current tag colour at each access."""
    if name == "TAG_COLOR":
        return tag_colour()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class TextStyle(NamedTuple):
    """Font and ink of one piece of text."""

    font: QFont
    color: QColor

    def with_bold(self, bold: bool) -> TextStyle:
        """The same style, bold or regular."""
        chosen = QFont(self.font)
        chosen.setBold(bold)
        return TextStyle(chosen, self.color)


class RowStyles(NamedTuple):
    """The three text styles of a row."""

    plain: TextStyle
    bold: TextStyle
    muted: TextStyle

    @staticmethod
    def of(font: QFont) -> RowStyles:
        """The styles for a row drawn in ``font``."""
        plain = TextStyle(font, text_colour()).with_bold(False)
        return RowStyles(plain, plain.with_bold(True), TextStyle(font, folder_colour()))


def line_height(font: QFont) -> int:
    """Pixels from one text line to the next."""
    return QFontMetrics(font).height() + 2


def draw_text_at(painter: QPainter, style: TextStyle, x: int, y: int, text: str) -> int:
    """Draw ``text`` with its top at ``y``; returns the x where the next text starts."""
    metrics = QFontMetrics(style.font)
    painter.setFont(style.font)
    painter.setPen(style.color)
    painter.drawText(x, y + metrics.ascent(), text)
    return x + metrics.horizontalAdvance(text)


def draw_text_left_of(painter: QPainter, style: TextStyle, right: int, y: int, text: str) -> int:
    """Draw ``text`` so that it ends at ``right``; returns the x where it starts."""
    width = QFontMetrics(style.font).horizontalAdvance(text)
    draw_text_at(painter, style, right - width, y, text)
    return right - width


def draw_snippet(
    painter: QPainter, styles: RowStyles, hit: SearchHit, *, x: int, y: int, right: int
) -> None:
    """The snippet of ``hit`` from ``x`` to ``right``: matched words bold, the last piece elided."""
    for piece, matched in snippet_pieces(hit):
        style = styles.bold if matched else styles.plain
        room = right - x
        if room <= 0:
            return
        metrics = QFontMetrics(style.font)
        if metrics.horizontalAdvance(piece) > room:
            shown = metrics.elidedText(piece, Qt.TextElideMode.ElideRight, room)
            draw_text_at(painter, style, x, y, shown)
            return
        x = draw_text_at(painter, style, x, y, piece)


def snippet_pieces(hit: SearchHit) -> list[tuple[str, bool]]:
    """The snippet cut at its highlights: ``(text, is_matched)`` pieces in reading order."""
    pieces: list[tuple[str, bool]] = []
    cursor = 0
    for start, end in sorted(hit.highlights):
        pieces.append((hit.snippet[cursor:start], False))
        pieces.append((hit.snippet[start:end], True))
        cursor = end
    pieces.append((hit.snippet[cursor:], False))
    return pieces


def elide(font: QFont, text: str, width: int) -> str:
    """``text`` cut with an ellipsis at its right edge to fit ``width`` pixels."""
    return QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, max(0, width))


def badge_for(kind: FileKind) -> tuple[str, str]:
    """The catalog key of the badge text and the token colour (``#RRGGBB``) for ``kind``."""
    key, colour = _BADGES[kind]
    return key, colour()


def draw_badge(
    painter: QPainter, styles: RowStyles, rect: QRect, kind: FileKind, catalog: Catalog
) -> int:
    """The rounded file-type badge at the left of a row; returns the x where the text starts."""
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
    painter.setPen(badge_ink())
    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, catalog.t(key))
    return box.right() + BADGE_GAP


def unit_text(catalog: Catalog, hit: SearchHit) -> str:
    """``page 25``: the unit label and number of a hit."""
    return catalog.t("row.unit", label=catalog.t(f"unit.{hit.unit_label}"), number=hit.unit_number)


def draw_line(painter: QPainter, style: TextStyle, area: QRect, line: int, text: str) -> None:
    """One line of plain text in ``area`` (line 0 is the top), elided at its right edge."""
    y = area.top() + line * line_height(style.font)
    draw_text_at(painter, style, area.left(), y, elide(style.font, text, area.width()))


def modified_day(hit: SearchHit) -> str | None:
    """The local day the file was modified, ``YYYY-MM-DD``; ``None`` when not read (M11-T13)."""
    if hit.file_mtime_ns == 0:
        return None
    return datetime.fromtimestamp(hit.file_mtime_ns // 1_000_000_000).date().isoformat()


def snippet_top(styles: RowStyles, area: QRect) -> int:
    """The top of the snippet line: the third line of a row."""
    return area.top() + 2 * line_height(styles.plain.font)
