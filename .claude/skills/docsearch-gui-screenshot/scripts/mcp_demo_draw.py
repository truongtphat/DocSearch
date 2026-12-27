"""Draws the chat window of the README AI demo (``mcp_demo_gif.py``) in the app's own style.

Only drawing: every text comes in through ``ChatText``. Pictures are drawn at twice their size and
reduced, so round corners and letters are smooth. Fonts are the ones the app ships.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_gif import bordered

import docsearch.gui

FONTS = Path(docsearch.gui.__file__).parent / "resources" / "fonts"
WIDTH, HEIGHT = 1200, 675  # the size of readme-demo.gif, so both look alike in the README
SCALE = 2
MARGIN = 48
BAR_H = 64
RADIUS = 14
ROW_H = 42  # one line of the quote or the answer
CARD_TOP = 218
Colour = tuple[int, int, int]
Font = ImageFont.FreeTypeFont
PAGE, CARD, LINE = (243, 246, 250), (255, 255, 255), (221, 227, 235)
INK, DIM, BLUE = (15, 23, 42), (84, 98, 118), (26, 115, 232)
GREEN, GREEN_BG, RED, MARK = (21, 128, 61), (220, 252, 231), (229, 72, 77), (255, 236, 150)


@dataclass(frozen=True)
class ChatText:
    """The texts of the chat window."""

    question: str
    query: str
    file_name: str
    place: str
    quote: str
    answer: str
    source: str
    footer: str


@dataclass(frozen=True)
class Shown:
    """How much of the chat a frame shows: letters of the question and answer, and the steps."""

    question: int
    searching: bool = False
    found: bool = False
    answer: int = 0


def wrap(text: str, font: Font, width: float) -> list[str]:
    """``text`` split at spaces into lines at most ``width`` wide."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if current and font.getlength(candidate) > width:
            lines.append(current)
            candidate = word
        current = candidate
    return [*lines, current] if current else lines


class ChatCanvas:
    """Draws one frame of the chat."""

    def __init__(self, text: ChatText) -> None:
        self.text = text
        self.title = _font("BeVietnamPro-SemiBold.ttf", 24)
        self.body = _font("Inter-Regular.ttf", 28)
        self.strong = _font("Inter-SemiBold.ttf", 26)
        self.small = _font("Inter-Medium.ttf", 18)

    def frame(self, shown: Shown) -> Image.Image:
        """The chat window with the parts ``shown`` asks for."""
        image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), PAGE)
        draw = ImageDraw.Draw(image)
        self._bar(draw)
        self._question(draw, shown.question)
        if shown.searching:
            self._step(draw, done=shown.found)
        if shown.found:
            self._result(draw)
        if shown.answer:
            self._answer(draw, shown.answer)
        self._write(draw, (WIDTH / 2, HEIGHT - 28), self.text.footer, (self.small, DIM), "mm")
        return bordered(image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))

    def _bar(self, draw: ImageDraw.ImageDraw) -> None:
        _box(draw, (0, 0, WIDTH, BAR_H), CARD, radius=0)
        _box(draw, (0, BAR_H - 1, WIDTH, BAR_H), LINE, radius=0)
        self._write(draw, (MARGIN, BAR_H / 2), "Your AI app", (self.title, INK), "lm")
        label = "DocSearch connected · read-only"
        width = self._width(label, self.small) + 32
        left = WIDTH - MARGIN - width
        _box(draw, (left, 14, left + width, 50), GREEN_BG, radius=18)
        self._write(draw, (left + 16, BAR_H / 2), label, (self.small, GREEN), "lm")

    def _question(self, draw: ImageDraw.ImageDraw, letters: int) -> None:
        typed = self.text.question[:letters]
        if not typed:
            return
        width = self._width(typed, self.body) + 44
        _box(draw, (WIDTH - MARGIN - width, 88, WIDTH - MARGIN, 148), BLUE)
        self._write(draw, (WIDTH - MARGIN - width + 22, 118), typed, (self.body, CARD), "lm")

    def _step(self, draw: ImageDraw.ImageDraw, *, done: bool) -> None:
        colour = GREEN if done else BLUE
        draw.ellipse(_scaled((MARGIN, 180, MARGIN + 14, 194)), fill=colour)
        verb = "Searched your files for" if done else "Searching your files for"
        label = f"{verb} “{self.text.query}”"
        self._write(draw, (MARGIN + 28, 187), label, (self.small, DIM), "lm")

    def _result(self, draw: ImageDraw.ImageDraw) -> None:
        lines = self._quote_lines()
        middle = CARD_TOP + 38
        _box(draw, (MARGIN, CARD_TOP, WIDTH - MARGIN, self._result_bottom()), CARD, outline=LINE)
        _box(draw, (MARGIN + 22, middle - 17, MARGIN + 82, middle + 17), RED, radius=6)
        self._write(draw, (MARGIN + 52, middle), "PDF", (self.small, CARD), "mm")
        self._write(draw, (MARGIN + 100, middle), self.text.file_name, (self.strong, INK), "lm")
        self._write(draw, (WIDTH - MARGIN - 22, middle), self.text.place, (self.small, DIM), "rm")
        for row, line in enumerate(lines):
            y = CARD_TOP + 94 + row * ROW_H
            left = MARGIN + 100
            _box(draw, (left - 5, y - 18, left + self._width(line, self.body) + 5, y + 19), MARK, 4)
            self._write(draw, (left, y), line, (self.body, INK), "lm")

    def _quote_lines(self) -> list[str]:
        return wrap(self.text.quote, self.body, (WIDTH - 2 * MARGIN - 130) * SCALE)

    def _result_bottom(self) -> int:
        return CARD_TOP + 82 + len(self._quote_lines()) * ROW_H

    def _answer(self, draw: ImageDraw.ImageDraw, letters: int) -> None:
        # Wrapped as a whole first, so words do not jump to the next line while they are typed.
        lines = wrap(self.text.answer, self.body, (WIDTH - 2 * MARGIN - 56) * SCALE)
        top = self._result_bottom() + 22
        bottom = top + len(lines) * ROW_H + 72
        _box(draw, (MARGIN, top, WIDTH - MARGIN, bottom), CARD, outline=LINE)
        left = letters
        for row, line in enumerate(lines):
            at = (MARGIN + 26, top + 38 + row * ROW_H)
            self._write(draw, at, line[:left], (self.body, INK), "lm")
            left = max(left - len(line) - 1, 0)
        if letters >= len(self.text.answer):
            y = bottom - 32
            self._write(draw, (MARGIN + 26, y), self.text.source, (self.small, BLUE), "lm")

    def _width(self, text: str, font: Font) -> float:
        return font.getlength(text) / SCALE

    def _write(
        self,
        draw: ImageDraw.ImageDraw,
        at: tuple[float, float],
        text: str,
        style: tuple[Font, Colour],
        anchor: str,
    ) -> None:
        font, colour = style
        draw.text((at[0] * SCALE, at[1] * SCALE), text, font=font, fill=colour, anchor=anchor)


def _font(name: str, size: int) -> Font:
    return ImageFont.truetype(str(FONTS / name), size * SCALE)


def _scaled(box: Sequence[float]) -> tuple[float, float, float, float]:
    left, top, right, bottom = box
    return (left * SCALE, top * SCALE, right * SCALE, bottom * SCALE)


def _box(
    draw: ImageDraw.ImageDraw,
    box: Sequence[float],
    fill: Colour,
    radius: int = RADIUS,
    outline: Colour | None = None,
) -> None:
    draw.rounded_rectangle(
        _scaled(box), radius * SCALE, fill=fill, outline=outline, width=SCALE if outline else 0
    )
