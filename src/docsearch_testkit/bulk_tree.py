# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Bulk generator for the performance smoke test (M2-T14): many small nested text PDFs.

Each file has one page with a fictional company header, one body line that carries a unique
search token (``token_for``) and a footer. Folder depth, folder names and file names vary by
index so that the tree looks like a real archive (Vietnamese names, NFC, nested levels).
Every name is fictional. The generator writes only under the directory it is given.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

import pymupdf

FONT_NAME = "notos"
FONT_SIZE = 10
MARGIN = 56
PAGE_WIDTH, PAGE_HEIGHT = 595, 842
YEARS = ("2021", "2022", "2023", "2024")
GROUPS = ("Hợp đồng", "Hóa đơn", "Báo cáo", "Thư từ", "Lưu trữ")
MAX_NESTING = 4
MIN_COUNT = 1
TOKEN_PREFIX = "HS"
COMPANY = "Công ty mẫu Hải Vân"
BODY = "Hợp đồng số {token} ngày 12 tháng 3 năm 2024 tổng cộng 1.500.000 VND"
FOOTER = "Trang 1/1"


def token_for(index: int) -> str:
    """The unique search token of file ``index`` (ASCII letters and digits)."""
    return f"{TOKEN_PREFIX}{index:05d}"


def relative_path(index: int) -> PurePosixPath:
    """The path of file ``index`` relative to the tree root (nested 1 to 5 levels)."""
    depth = index % (MAX_NESTING + 1)
    parts = [YEARS[index % len(YEARS)], GROUPS[index % len(GROUPS)]]
    parts.extend(f"Đợt {(index // 7 + level) % 9 + 1}" for level in range(depth))
    name = f"tai_lieu_{index:05d}.pdf" if index % 2 == 0 else f"Tài liệu {index:05d}.pdf"
    return PurePosixPath(*parts, name)


def generate_bulk_tree(out_dir: Path, *, count: int) -> int:
    """Write ``count`` text PDFs under ``out_dir``; return how many were written.

    Raises:
        ValueError: ``count`` is below ``MIN_COUNT``.
    """
    if count < MIN_COUNT:
        raise ValueError(f"count must be at least {MIN_COUNT}, got {count}")
    out_dir.mkdir(parents=True, exist_ok=True)
    font = pymupdf.Font(FONT_NAME)
    for index in range(count):
        _write_one(out_dir / relative_path(index), index, font)
    return count


def _write_one(path: Path, index: int, font: pymupdf.Font) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    try:
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        page.insert_font(fontname=FONT_NAME, fontbuffer=font.buffer)
        page.insert_text((MARGIN, MARGIN + 12), COMPANY, fontname=FONT_NAME, fontsize=FONT_SIZE)
        body = BODY.format(token=token_for(index))
        page.insert_text((MARGIN, MARGIN + 40), body, fontname=FONT_NAME, fontsize=FONT_SIZE)
        page.insert_text(
            (MARGIN, PAGE_HEIGHT - MARGIN), FOOTER, fontname=FONT_NAME, fontsize=FONT_SIZE
        )
        doc.save(str(path), garbage=3, deflate=True)
    finally:
        doc.close()
