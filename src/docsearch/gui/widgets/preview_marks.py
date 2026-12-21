"""Marks of the preview (M14-T11): the colour per match kind, and the Qt objects that paint it.

``mark_colours`` is pure: it reads the theme tokens at call time, so a theme change is seen by the
next paint. Exact matches are amber, normalised matches (the typed word matched only after the
accents were removed) are blue. The current mark (the one match navigation is on) keeps its hue,
has a stronger fill and a 2 px border; the others have a 1 px border. The page image is never
recoloured: only these overlays follow the theme (M14 rule 7).

The Qt helpers at the bottom turn a :class:`MarkStyle` into a brush, a cosmetic pen (so the border
stays 1 or 2 px at any zoom), a rectangle on the page scene, or a text selection format.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QPen, QTextCharFormat
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene

from docsearch.domain.preview import Highlight
from docsearch.domain.search_explain import MatchKind
from docsearch.gui.theme import TOKENS, qcolor, rgba_color

PLAIN_BORDER_PX: Final = 1
CURRENT_BORDER_PX: Final = 2
Rgba = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class MarkStyle:
    """How one mark looks: the fill (RGBA), the border colour (``#RRGGBB``) and its width in px."""

    fill_rgba: Rgba
    border_hex: str
    border_px: int


def mark_colours(kind: MatchKind, current: bool) -> MarkStyle:
    """The look of one mark. Anything but a normalised match is drawn as exact."""
    if kind == MatchKind.NORMALIZED:
        return _normalized_style(current)
    return _exact_style(current)


def kind_at(kinds: Sequence[MatchKind], index: int) -> MatchKind:
    """How the mark at ``index`` matched; exact when the list is empty (browse) or too short."""
    return kinds[index] if 0 <= index < len(kinds) else MatchKind.EXACT


def _exact_style(current: bool) -> MarkStyle:
    fill = TOKENS.current_rgba if current else TOKENS.highlight_rgba
    return MarkStyle(fill, TOKENS.highlight_exact_border, _border_px(current))


def _normalized_style(current: bool) -> MarkStyle:
    alpha = TOKENS.current_rgba[3] if current else TOKENS.highlight_rgba[3]
    base = qcolor(TOKENS.highlight_normalized)
    return MarkStyle(
        (base.red(), base.green(), base.blue(), alpha),
        TOKENS.highlight_normalized_border,
        _border_px(current),
    )


def _border_px(current: bool) -> int:
    return CURRENT_BORDER_PX if current else PLAIN_BORDER_PX


# --- Qt helpers -------------------------------------------------------------------------------
def brush(rgba: Rgba) -> QBrush:
    """A solid brush of one RGBA colour."""
    return QBrush(rgba_color(rgba))


def mark_brush(style: MarkStyle) -> QBrush:
    """The fill of a mark."""
    return brush(style.fill_rgba)


def mark_pen(style: MarkStyle) -> QPen:
    """The border of a mark: a cosmetic pen, so its width does not grow with the zoom."""
    pen = QPen(qcolor(style.border_hex))
    pen.setWidthF(float(style.border_px))
    pen.setCosmetic(True)
    return pen


def add_rect(
    scene: QGraphicsScene, box: Highlight, width: float, height: float
) -> QGraphicsRectItem:
    """One highlight rectangle, from page fractions to scene units (pixels of the image).

    The rectangle starts with no border; :func:`mark_pen` and :func:`mark_brush` colour it.
    """
    rect = QRectF(
        box.x0 * width, box.y0 * height, (box.x1 - box.x0) * width, (box.y1 - box.y0) * height
    )
    item = scene.addRect(rect, QPen(Qt.PenStyle.NoPen))
    item.setZValue(1)
    return item


def mark_format(style: MarkStyle) -> QTextCharFormat:
    """The selection format of one match in a text unit (the fill is the background)."""
    fmt = QTextCharFormat()
    fmt.setBackground(mark_brush(style))
    return fmt
