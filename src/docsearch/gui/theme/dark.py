"""Dark token set (M14-T03, plan section 2.2): the light set with the colours changed.

Only colour fields differ. Sizes, radii, fonts, the type scale, gradients, chart, tray and badge
colours are the light ones, because they read on dark too. ``tests/gui/test_theme_dark.py`` checks
the text pairs against WCAG 4.5:1 (and 3:1 for disabled text).
"""

from __future__ import annotations

from dataclasses import replace

from docsearch.gui.theme.tokens import LIGHT_TOKENS, Tokens

DARK_TOKENS: Tokens = replace(
    LIGHT_TOKENS,
    page="#13161A",
    card="#1B1F24",
    surface_hover="#232830",
    border="#2D333B",
    border_strong="#3B4450",
    text="#F1F5F9",
    text_secondary="#94A3B8",
    # Lighter than the plan's #7C8AA0 so it stays 4.5:1 on selection and hover rows too.
    muted="#8794AA",
    disabled_text="#64748B",
    primary="#3B82F6",
    primary_hover="#60A5FA",
    primary_pressed="#2563EB",
    primary_text="#0B1220",
    selection="#1E293B",
    focus_ring="#60A5FA",
    # Opaque equivalents of the plan's translucent highlights, readable on the dark card.
    highlight_exact="#5B5316",
    highlight_exact_border="#EAB308",
    highlight_normalized="#1E3A5F",
    highlight_normalized_border="#60A5FA",
    success="#4ADE80",
    success_bg="#12301F",
    danger="#F87171",
    danger_bg="#3A1A1C",
    danger_border="#5A2A2E",
    warning="#FBBF24",
    warning_bg="#33280F",
    warning_border="#5C4A14",
    icon_dot_ring="#1B1F24",
)
