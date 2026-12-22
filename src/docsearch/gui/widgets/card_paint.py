"""Painting of the page chips of a result card (M14-T10) and the card's geometry. Qt drawing only.

A file row is a card of four text lines: the name and the summary, the folder, the page chips and
the best snippet. Every size is taken from the font, so the card scales with the text. The painter
and the click handler get the chips from :func:`card_chips`, so they always agree.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPen

from docsearch.domain.models import FileGroup
from docsearch.gui.i18n import Catalog
from docsearch.gui.i18n.plural import count_key, unit_name_key
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.chip_layout import (
    CHIP_PAD_X,
    ActiveUnit,
    ChipLayout,
    layout_chips,
)
from docsearch.gui.widgets.row_paint import (
    ARROW_ZONE_PX,
    BADGE_GAP,
    BADGE_WIDTH,
    PADDING_X,
    PADDING_Y,
    RowStyles,
    TextStyle,
    draw_text_at,
    line_height,
    text_colour,
)

CARD_LINES = 4
CHIP_BOTTOM_GAP_PX = 3  # clear space between the chips and the snippet line under them (M14-T20)
CHIP_RADIUS = 4


def card_row_height(font: QFont) -> int:
    """The height of a file row: four text lines and the padding above and below."""
    return 2 * PADDING_Y + CARD_LINES * line_height(font)


def card_text_left(rect: QRect) -> int:
    """The x where the text of a card starts, to the right of its badge."""
    # The badge is drawn from ``rect.left() + PADDING_X`` over BADGE_WIDTH pixels; QRect.right()
    # is inclusive, so the badge ends one pixel before that sum (see ``draw_badge``).
    return rect.left() + PADDING_X + BADGE_WIDTH - 1 + BADGE_GAP


def chip_band(rect: QRect, font: QFont) -> tuple[int, int]:
    """The top and the height of the chips of a card: one text line, a little above the snippet."""
    line = line_height(font)
    bottom = rect.top() + PADDING_Y + 3 * line - CHIP_BOTTOM_GAP_PX
    return bottom - line, line


class CatalogChipMetrics:
    """The chip texts of one file, from the catalog, and their widths in ``font``."""

    def __init__(self, catalog: Catalog, font: QFont, unit_label: str) -> None:
        self._catalog = catalog
        self._font = font
        self._unit_label = unit_label

    def chip_text(self, unit: int) -> str:
        """``Trang 2``: the capitalised unit label and the number."""
        label = self._catalog.t(f"unit_chip.{self._unit_label}")
        return self._catalog.t("row.chip", label=label, number=unit)

    def more_text(self, count: int) -> str:
        """``+3``: the units without a chip."""
        return self._catalog.t("row.more_chips", count=count)

    def text_width(self, text: str) -> int:
        """The width of ``text`` in the chip font."""
        return QFontMetrics(self._font).horizontalAdvance(text)


def card_chips(
    rect: QRect,
    font: QFont,
    group: FileGroup,
    catalog: Catalog,
    active: int | None,
) -> ChipLayout:
    """The chips of the card ``rect`` for ``group``; ``active`` is the unit shown, if any."""
    top, height = chip_band(rect, font)
    metrics = CatalogChipMetrics(catalog, font, group.best.unit_label)
    return layout_chips(
        group.units,
        active,
        metrics,
        left=card_text_left(rect),
        right=rect.right() - ARROW_ZONE_PX,
        top=top,
        height=height,
    )


def summary_text(catalog: Catalog, group: FileGroup) -> str:
    """``Found 3 pages``: the number of matching units of the file, in the unit of the file."""
    label = catalog.t(unit_name_key(group.best.unit_label, group.hit_count))
    key = count_key("row.found_units", group.hit_count)
    return catalog.t(key, count=group.hit_count, label=label)


def active_unit_of(group: FileGroup, active: ActiveUnit | None) -> int | None:
    """The unit of ``group`` that the preview shows, or ``None`` when the preview is elsewhere."""
    if active is None or active.file_path != group.file_path:
        return None
    return active.unit


def draw_chips(
    painter: QPainter,
    styles: RowStyles,
    layout: ChipLayout,
    metrics: CatalogChipMetrics,
    shown: int | None,
) -> None:
    """The chips: the one of ``shown`` filled with the accent, the others outlined; then ``+N``."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for chip in layout.chips:
        is_shown = chip.unit == shown
        if is_shown:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor(TOKENS.primary))
            ink = qcolor(TOKENS.primary_text)
        else:
            painter.setPen(QPen(qcolor(TOKENS.border)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ink = text_colour()
        painter.drawRoundedRect(chip.rect, CHIP_RADIUS, CHIP_RADIUS)
        style = TextStyle(styles.plain.font, ink)
        x = chip.rect.left() + CHIP_PAD_X
        draw_text_at(
            painter, style, x, _text_top(chip.rect, style.font), metrics.chip_text(chip.unit)
        )
    if layout.more is not None:
        more = layout.more
        draw_text_at(
            painter,
            styles.muted,
            more.left(),
            _text_top(more, styles.muted.font),
            metrics.more_text(layout.hidden),
        )


def _text_top(rect: QRect, font: QFont) -> int:
    """The top of a line of text centred vertically in ``rect``."""
    return rect.top() + (rect.height() - QFontMetrics(font).height()) // 2
