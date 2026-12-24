"""Word boxes carry the OCR confidence of each word (M15-T12).

The confidence comes from column 11 of Tesseract's TSV output. A value of -1 means not measured
and gives ``None``; a value that is not a number is an OCR error. No Tesseract program is needed.
"""

from __future__ import annotations

import pytest

from docsearch.domain.preview import WordBox
from docsearch.ocr.base import OcrError
from docsearch.ocr.tesseract_engine import word_boxes

TSV_HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)
DPI = 72


def _word_row(left: int, conf: str, text: str) -> str:
    """One word row: a 10 by 20 pixel box at ``left``, 10 pixels from the top."""
    return f"5\t1\t1\t1\t1\t1\t{left}\t10\t10\t20\t{conf}\t{text}"


def _tsv(*rows: str) -> str:
    return "\n".join((TSV_HEADER, *rows)) + "\n"


def test_confidence_is_read_from_the_tsv_column() -> None:
    boxes = word_boxes(_tsv(_word_row(0, "91.5", "Seller")), DPI)
    assert len(boxes) == 1
    assert boxes[0].confidence == pytest.approx(91.5)


def test_minus_one_gives_no_confidence() -> None:
    boxes = word_boxes(_tsv(_word_row(0, "-1", "Seller")), DPI)
    assert boxes[0].confidence is None


def test_each_word_keeps_its_own_confidence() -> None:
    boxes = word_boxes(
        _tsv(_word_row(0, "80", "Tax"), _word_row(20, "-1", "code"), _word_row(40, "55", "42")),
        DPI,
    )
    assert [box.confidence for box in boxes] == [80.0, None, 55.0]


def test_a_bad_confidence_raises_ocr_error() -> None:
    with pytest.raises(OcrError):
        word_boxes(_tsv(_word_row(0, "high", "Seller")), DPI)


def test_positions_are_unchanged_by_the_confidence() -> None:
    dpi = 144
    boxes = word_boxes(_tsv(_word_row(72, "77", "Seller")), dpi)
    scale = 72 / dpi
    assert boxes[0].text == "Seller"
    assert boxes[0].x0 == pytest.approx(72 * scale)
    assert boxes[0].y0 == pytest.approx(10 * scale)
    assert boxes[0].x1 == pytest.approx((72 + 10) * scale)
    assert boxes[0].y1 == pytest.approx((10 + 20) * scale)


def test_word_box_confidence_defaults_to_none() -> None:
    box = WordBox(text="Seller", x0=0.0, y0=0.0, x1=10.0, y1=10.0)
    assert box.confidence is None
    assert box == WordBox(text="Seller", x0=0.0, y0=0.0, x1=10.0, y1=10.0, confidence=None)
