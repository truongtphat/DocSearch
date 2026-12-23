"""Tests for the text of the fictional showcase archive."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from showcase_text import DOCS, LEDGER_ROWS  # noqa: E402

pytestmark = pytest.mark.gui


def _all_text() -> str:
    parts = [str(cell) for row in LEDGER_ROWS for cell in row]
    for doc in DOCS:
        for block in doc.blocks:
            parts.append(block.text)
            parts.extend(cell for row in block.rows for cell in row)
    return "\n".join(parts)


def test_the_archive_shows_no_tax_code_phone_number_or_email() -> None:
    text = _all_text()
    assert re.search(r"\d{10}", text) is None  # tax codes and phone numbers have 10 digits or more
    assert "@" not in text
    assert "MST" not in text
