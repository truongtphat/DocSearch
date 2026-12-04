"""Legacy VNI / TCVN3 text in WordprocessingML runs (M4-T04).

A run whose ``w:rPr/w:rFonts`` names a legacy font (``w:ascii`` or ``w:hAnsi``, for example
``.VnTime`` or ``VNI-Times``) has its text decoded from that encoding. Runs with other fonts
are left alone; whole-section detection is done by ``docx.py``. A run that already holds
genuine Unicode Vietnamese is never decoded. Pure functions on parsed XML elements.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from docsearch.text.languages.vi.legacy_fonts import (
    LegacyEncoding,
    convert_legacy,
    detect_legacy_font_name,
    has_genuine_vietnamese,
)

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_RUN = _W + "r"
_TEXT = _W + "t"
_FONTS = _W + "rPr/" + _W + "rFonts"
_FONT_ATTRIBUTES = (_W + "ascii", _W + "hAnsi")


def run_encoding(run: ET.Element) -> LegacyEncoding | None:
    """Legacy encoding of a run's text, or None (no legacy font, no text, or Unicode text)."""
    encoding = _font_encoding(run)
    if encoding is None:
        return None
    raw = _raw_text(run)
    if not raw or has_genuine_vietnamese(raw):
        return None
    return encoding


def convert_run(run: ET.Element, text: str) -> str:
    """Return ``text`` (the run's text as collected) decoded when the run uses a legacy font."""
    encoding = run_encoding(run)
    return text if encoding is None else convert_legacy(text, encoding)


def has_legacy_run(elem: ET.Element) -> bool:
    """True when some run under ``elem`` has text that ``convert_run`` decodes."""
    return any(run_encoding(run) is not None for run in elem.iter(_RUN))


def _font_encoding(run: ET.Element) -> LegacyEncoding | None:
    fonts = run.find(_FONTS)
    if fonts is None:
        return None
    for attribute in _FONT_ATTRIBUTES:
        name = fonts.get(attribute)
        if name:
            encoding = detect_legacy_font_name(name)
            if encoding is not None:
                return encoding
    return None


def _raw_text(run: ET.Element) -> str:
    return "".join(node.text or "" for node in run.iter(_TEXT))
