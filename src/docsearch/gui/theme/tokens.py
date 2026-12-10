"""Design tokens of the desktop app (M8-T01, D-065): every colour, radius, spacing and font.

Plain Python with no Qt import, so it can be read anywhere in ``gui`` and in tests. Colours are
``"#RRGGBB"`` strings; the tray, tag and highlight values are the ones the app used before the
theme existed, so nothing changes visually there. Change the look by editing this file only.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Gradient:
    """Two colours of an accent gradient, from ``start`` to ``end``."""

    start: str
    end: str


@dataclass(frozen=True, slots=True)
class Tokens:
    """The look of the app: page, cards, text, accents, charts, tray icons, sizes and fonts."""

    page: str = "#F4F6FA"
    card: str = "#FFFFFF"
    border: str = "#E4E8F0"
    text: str = "#1F2937"
    muted: str = "#6B7280"
    primary: str = "#1E88E5"
    primary_hover: str = "#1976D2"
    primary_text: str = "#FFFFFF"
    selection: str = "#E3F0FD"
    danger: str = "#D64545"
    warning: str = "#B06000"
    purple: Gradient = Gradient("#7B6CF6", "#A08CFF")
    blue: Gradient = Gradient("#1EA7F2", "#38C7F5")
    green: Gradient = Gradient("#22B573", "#5FD08F")
    orange: Gradient = Gradient("#F59E2B", "#F7C35A")
    chart: tuple[str, ...] = ("#7B6CF6", "#1EA7F2", "#22B573", "#F59E2B", "#EF5DA8", "#8A8F98")
    tray_idle: str = "#2E9E44"
    tray_working: str = "#2B6FD6"
    tray_paused: str = "#8A8F98"
    tray_problem: str = "#D64545"
    icon_background: str = "#1E88E5"  # the same value as primary
    icon_page: str = "#FFFFFF"
    icon_page_fold: str = "#BBDEFB"
    icon_lines: str = "#90CAF9"
    icon_lens: str = "#0D47A1"
    icon_dot_ring: str = "#FFFFFF"
    badge_pdf: str = "#E5484D"
    badge_word: str = "#2B6FD6"
    badge_excel: str = "#22B573"
    badge_other: str = "#8A8F98"
    highlight_rgba: tuple[int, int, int, int] = (255, 220, 0, 110)
    current_rgba: tuple[int, int, int, int] = (255, 140, 0, 160)
    radius: int = 8
    gap: int = 16
    padding: int = 12
    font_family: str = "Segoe UI"
    font_size_pt: int = 10
    title_size_pt: int = 11
    tile_number_size_pt: int = 22
    dialog_min_width: int = 560
    dialog_min_height: int = 520
    help_width: int = 720
    help_height: int = 640
    wizard_min_width: int = 640
    wizard_min_height: int = 480


TOKENS = Tokens()
