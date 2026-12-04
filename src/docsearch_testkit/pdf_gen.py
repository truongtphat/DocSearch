# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Set A generator: text PDFs in nested folders with exact per-page ground truth.

Each page is: a header line (company), body lines, a footer ``Trang n/total``. One
``insert_text`` call per line at a fixed baseline, so extraction returns the lines
exactly as written. The generator never wraps text. A hyphen-split word is drawn on two
lines, but its truth text holds the joined word (``_logical_lines``).
"""

from __future__ import annotations

import random
from pathlib import Path

import pymupdf

from docsearch_testkit import corpus
from docsearch_testkit.truth import TruthFile, TruthUnit, write_truth

_HYPHEN_PAIR_SET = frozenset(corpus.HYPHEN_PAIRS)
PAGE_RECT = pymupdf.paper_rect("a4")
MARGIN = 56
FONT_SIZE = 11
LINE_HEIGHT = 15
DOC_TYPES = ("contract", "invoice", "report", "letter_en", "memo_mixed")
FONT_NAME = "notos"
MAX_BODY_LINES = 40
LONG_DOC_PAGES = 12
LONG_DOC_EVERY = 10
NESTED_EVERY = 7
NESTED_LEVELS = ("a", "b", "c", "d", "e", "f")
YEARS = (2021, 2022, 2023, 2024)
FOLDERS = ("Hop dong", "Hóa đơn", "Bao cao", "Thu tu")
ASCII_STEMS = {
    "contract": "HD_thue_nha",
    "invoice": "HD_mua_ban",
    "report": "BC_quy",
    "letter_en": "Letter_EN",
    "memo_mixed": "Memo_mixed",
}
VI_STEMS = {
    "contract": "Hợp đồng mua bán",
    "invoice": "Hóa đơn",
    "report": "Báo cáo quý",
    "letter_en": "Thư tiếng Anh",
    "memo_mixed": "Biên bản ghi nhớ",
}
HEADER_BASELINE = MARGIN + 12
BODY_TOP = HEADER_BASELINE + 2 * LINE_HEIGHT
FOOTER_BASELINE = PAGE_RECT.height - MARGIN
METADATA = {
    "producer": "docsearch_testkit",
    "creationDate": "D:20240101000000",
    "modDate": "D:20240101000000",
}


def generate_set_a(
    out_dir: Path, *, count: int = 60, seed: int = 1234, coverage: bool = True
) -> list[Path]:
    """Write ``count`` text PDFs with truth sidecars under ``out_dir``; return sorted paths.

    ``coverage=False`` leaves out the diacritic coverage block (isolated letters) from every
    page; the rest of the text is unchanged. The OCR accuracy corpus uses it (D-035).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [_write_document(out_dir, index, seed, coverage) for index in range(count)]
    return sorted(paths)


def _write_document(out_dir: Path, index: int, seed: int, coverage: bool) -> Path:
    rng = random.Random(seed * 1000 + index)
    doc_type = DOC_TYPES[index % len(DOC_TYPES)]
    page_total = LONG_DOC_PAGES if (index + 1) % LONG_DOC_EVERY == 0 else rng.randint(1, 5)
    rel_parts = _relative_parts(index, doc_type)
    company = corpus.company_name(rng)
    pages = [
        _page_lines(doc_type, rng, company, number, page_total, coverage=coverage)
        for number in range(1, page_total + 1)
    ]
    path = out_dir.joinpath(*rel_parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save_pdf(path, pages)
    truth = TruthFile(
        file="/".join(rel_parts),
        kind="pdf",
        units=tuple(
            TruthUnit(number=number, text="\n".join(_logical_lines(lines)))
            for number, lines in enumerate(pages, start=1)
        ),
        seed=seed * 1000 + index,
    )
    write_truth(path, truth)
    return path


def _logical_lines(lines: list[str]) -> list[str]:
    """Return the text as the author meant it: each hyphen-split word joined into one line.

    The drawn page keeps the split (``to-`` on one line, ``án`` on the next). The known
    pairs from ``corpus.HYPHEN_PAIRS`` are joined here, independently of the extractor's
    rule, so the truth is not derived from the code under test.
    """
    logical: list[str] = []
    index = 0
    while index < len(lines):
        if index + 1 < len(lines) and (lines[index], lines[index + 1]) in _HYPHEN_PAIR_SET:
            logical.append(lines[index][:-1] + lines[index + 1])
            index += 2
        else:
            logical.append(lines[index])
            index += 1
    return logical


def _relative_parts(index: int, doc_type: str) -> tuple[str, ...]:
    year = YEARS[(index // len(FOLDERS)) % len(YEARS)]
    folder = FOLDERS[index % len(FOLDERS)]
    if index % 2 == 0:
        name = f"{ASCII_STEMS[doc_type]}_{index:03d}.pdf"
    else:
        name = f"{VI_STEMS[doc_type]} {index:02d}.pdf"
    nested = NESTED_LEVELS if (index + 1) % NESTED_EVERY == 0 else ()
    return (str(year), folder, *nested, name)


def _page_lines(
    doc_type: str,
    rng: random.Random,
    company: str,
    number: int,
    total: int,
    *,
    coverage: bool,
) -> list[str]:
    body = corpus.document_lines(doc_type, rng, coverage=coverage)
    if len(body) > MAX_BODY_LINES:
        raise ValueError(f"page body has {len(body)} lines, maximum is {MAX_BODY_LINES}")
    return [company, *body, f"Trang {number}/{total}"]


def _save_pdf(path: Path, pages: list[list[str]]) -> None:
    doc = pymupdf.open()
    font = pymupdf.Font(FONT_NAME)
    try:
        for lines in pages:
            page = doc.new_page(width=PAGE_RECT.width, height=PAGE_RECT.height)
            page.insert_font(fontname=FONT_NAME, fontbuffer=font.buffer)
            _draw_page(page, lines, font)
        doc.set_metadata(METADATA)
        doc.save(str(path), garbage=3, deflate=True)
    finally:
        doc.close()


def _draw_page(page: pymupdf.Page, lines: list[str], font: pymupdf.Font) -> None:
    header, body, footer = lines[0], lines[1:-1], lines[-1]
    _draw_line(page, HEADER_BASELINE, header, font)
    for offset, line in enumerate(body):
        _draw_line(page, BODY_TOP + offset * LINE_HEIGHT, line, font)
    _draw_line(page, FOOTER_BASELINE, footer, font)


def _draw_line(page: pymupdf.Page, baseline: float, text: str, font: pymupdf.Font) -> None:
    max_width = PAGE_RECT.width - 2 * MARGIN
    if font.text_length(text, fontsize=FONT_SIZE) > max_width:
        raise ValueError("line is wider than the printable area")
    page.insert_text((MARGIN, baseline), text, fontname=FONT_NAME, fontsize=FONT_SIZE)
