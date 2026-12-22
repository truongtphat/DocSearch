"""Design tokens of the desktop app (M8-T01, D-065; light look M14-T02): every colour, radius,
spacing, type size, control height and font.

Plain Python with no Qt import, so it can be read anywhere in ``gui`` and in tests. Colours are
``"#RRGGBB"`` strings. The light values follow ``docs/ui-ux-refactor-plan.md`` section 2.1, 3 and 4.
The tray, tag, chart and highlight-rgba values are unchanged. Change the look by editing this file.

M14-T03: ``LIGHT_TOKENS`` is the light set and ``dark.py`` holds the dark one. ``TOKENS`` is a proxy
that always reads the active set, so the ~100 call sites that read ``TOKENS.x`` at paint or build
time follow the theme without an edit. The active set is the one piece of process state in this
package: the app shows one theme at a time, so one holder is enough (set by the theme controller).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast


@dataclass(frozen=True, slots=True)
class Gradient:
    """Two colours of an accent gradient, from ``start`` to ``end``."""

    start: str
    end: str


@dataclass(frozen=True, slots=True)
class Tokens:
    """The look of the app: page, cards, text, accents, charts, tray icons, sizes and fonts."""

    page: str = "#F4F7FA"
    card: str = "#FFFFFF"
    surface_hover: str = "#EEF2F6"
    border: str = "#E2E8F0"
    border_strong: str = "#CBD5E1"
    text: str = "#0F172A"
    text_secondary: str = "#475569"
    muted: str = "#5A6A80"
    disabled_text: str = "#94A3B8"
    primary: str = "#1A73E8"
    primary_hover: str = "#1557B0"
    primary_pressed: str = "#174EA6"
    primary_text: str = "#FFFFFF"
    selection: str = "#E8F0FE"
    # The keyboard focus ring of every control (M14-T12); the same blue as primary in light mode.
    focus_ring: str = "#1A73E8"
    highlight_exact: str = "#FFF3A1"
    highlight_exact_border: str = "#EAB308"
    highlight_normalized: str = "#BFDBFE"
    highlight_normalized_border: str = "#1A73E8"
    success: str = "#15803D"
    success_bg: str = "#DCFCE7"
    danger: str = "#B91C1C"
    danger_bg: str = "#FEE2E2"
    danger_border: str = "#FECACA"
    warning: str = "#B45309"
    warning_bg: str = "#FEF3C7"
    warning_border: str = "#FDE68A"
    purple: Gradient = Gradient("#7B6CF6", "#A08CFF")
    blue: Gradient = Gradient("#1EA7F2", "#38C7F5")
    green: Gradient = Gradient("#22B573", "#5FD08F")
    orange: Gradient = Gradient("#F59E2B", "#F7C35A")
    chart: tuple[str, ...] = ("#7B6CF6", "#1EA7F2", "#22B573", "#F59E2B", "#EF5DA8", "#8A8F98")
    tray_idle: str = "#2E9E44"
    tray_working: str = "#2B6FD6"
    tray_paused: str = "#8A8F98"
    tray_problem: str = "#D64545"
    icon_dot_ring: str = "#FFFFFF"
    badge_pdf: str = "#E5484D"
    badge_word: str = "#2B6FD6"
    badge_excel: str = "#22B573"
    badge_other: str = "#8A8F98"
    highlight_rgba: tuple[int, int, int, int] = (255, 220, 0, 110)
    current_rgba: tuple[int, int, int, int] = (255, 140, 0, 160)
    radius: int = 8
    control_radius: int = 6
    # Qt drops a border-radius above half the height, so the pills and chips use half their own
    # height instead (stylesheet_controls); this value is no longer read by the stylesheet.
    pill_radius: int = 999
    dot_diameter_px: int = 10  # the status dot of the footer: a disc, centred (M14-T20)
    chip_radius: int = 4
    space: tuple[int, ...] = (4, 8, 12, 16, 20, 24)  # the 4 px spacing grid
    gap: int = 16
    padding: int = 12
    # Type scale (M14-T02, plan section 3): size in px, weight, line-height factor.
    type_title_px: int = 18
    type_title_weight: int = 600
    type_title_line: float = 1.3
    type_search_px: int = 15
    type_search_weight: int = 400
    type_search_line: float = 1.4
    type_result_px: int = 14
    type_result_weight: int = 600
    type_result_line: float = 1.4
    type_body_px: int = 13
    type_body_weight: int = 400
    type_body_line: float = 1.45
    type_meta_px: int = 12
    type_meta_weight: int = 400
    type_meta_line: float = 1.4
    type_badge_px: int = 11
    type_badge_weight: int = 500
    type_badge_line: float = 1.35
    # Control heights in px (never a pill below 24 px: the Vietnamese diacritic rule).
    button_height: int = 34
    button_small_height: int = 30
    chip_height: int = 28
    page_chip_height: int = 22
    pill_min_height: int = 24
    dialog_min_width: int = 560
    dialog_min_height: int = 520
    help_width: int = 720
    help_height: int = 640
    wizard_min_width: int = 640
    wizard_min_height: int = 480
    # Font families, most preferred first (plain tuples; see ``theme.family_stack``).
    font_heading: tuple[str, ...] = ("Be Vietnam Pro", "Segoe UI Variable", "Segoe UI")
    font_body: tuple[str, ...] = ("Inter", "Be Vietnam Pro", "Segoe UI")
    font_mono: tuple[str, ...] = ("Cascadia Mono", "Consolas")
    # Kept for the code that reads a single family and point size.
    font_family: str = "Segoe UI"
    font_size_pt: int = 10
    title_size_pt: int = 11
    tile_number_size_pt: int = 22


LIGHT_TOKENS: Tokens = Tokens()


class _ActiveHolder:
    """The token set the app shows now; light until the theme controller changes it."""

    __slots__ = ("current",)

    def __init__(self) -> None:
        self.current: Tokens = LIGHT_TOKENS


_ACTIVE = _ActiveHolder()


class _ActiveTokens:
    """Reads and writes go to the active set; a write fails as it does on a frozen ``Tokens``."""

    __slots__ = ()

    def __getattr__(self, name: str) -> Any:
        return getattr(_ACTIVE.current, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(_ACTIVE.current, name, value)


TOKENS: Tokens = cast(Tokens, _ActiveTokens())


def set_active_tokens(tokens: Tokens) -> None:
    """Make ``tokens`` the set that ``TOKENS`` reads from now on."""
    _ACTIVE.current = tokens


def active_tokens() -> Tokens:
    """The token set currently shown (the value behind ``TOKENS``)."""
    return _ACTIVE.current
