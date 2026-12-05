"""Real Word PDF export of a synthetic .docx (M8-T13). Skipped when Word is not installed."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from docsearch.platform.word_com import WordConverter
from docsearch_testkit.docx_gen import generate_docx_set

WORD_INSTALLED = WordConverter().is_available()
needs_word = pytest.mark.skipif(not WORD_INSTALLED, reason="Microsoft Word is not installed")


@pytest.mark.windows
@needs_word
def test_word_renders_a_readable_pdf_and_keeps_the_original(tmp_path: Path) -> None:
    source = generate_docx_set(tmp_path / "gen", count=1, seed=5)[0]
    before = (source.read_bytes(), source.stat().st_mtime_ns)
    target = tmp_path / "rendered.pdf"

    WordConverter().convert_to_pdf(source, target)

    with pymupdf.open(target) as rendered:
        assert rendered.page_count >= 1
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
