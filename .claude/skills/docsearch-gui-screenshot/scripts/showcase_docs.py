# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Write the fictional office archive (``showcase_text``) as PDF, scanned PDF, Word and Excel files.

PDFs are laid out from HTML with the app's own bundled font; Word files are small hand-built
packages, as in the testkit; a scanned document is its PDF page turned into a slightly tilted
grey picture, with no text layer, so DocSearch has to read it with OCR.
"""

from __future__ import annotations

import io
import zipfile
from html import escape
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image
from showcase_text import DOCS, LEDGER_PATH, LEDGER_ROWS, Block, Doc, Kind

import docsearch.gui
from docsearch.common.errors import DocSearchError
from docsearch_testkit.docx_gen import CONTENT_TYPES, NS_DECL, ROOT_RELS, XML_HEADER
from docsearch_testkit.scan_effects import apply_effects
from docsearch_testkit.xlsx_gen import SheetSpec, write_workbook

FONT_DIR = Path(docsearch.gui.__file__).parent / "resources" / "fonts"
PAGE = pymupdf.paper_rect("a4")
MARGINS = (62, 30, -62, -40)
SCAN_DPI = 200
SCAN_SEED = 7
SCAN_STEPS = ({"name": "tilt", "max_degrees": 0.8}, {"name": "noise", "sigma": 3})
CSS = """
@font-face {font-family: doc; src: url(BeVietnamPro-Regular.ttf);}
@font-face {font-family: doc; font-weight: bold; src: url(BeVietnamPro-SemiBold.ttf);}
* {font-family: doc; font-size: 11pt; line-height: 1.45; color: #1f2937;}
.center {text-align: center; margin: 0 0 3pt 0;}
.title {text-align: center; font-weight: bold; font-size: 17pt; margin: 14pt 0 8pt 0;
        color: #0f3d75;}
.heading {font-weight: bold; font-size: 12pt; margin: 13pt 0 4pt 0; color: #0f3d75;}
.text {margin: 0 0 5pt 0;}
table {width: 100%; margin: 6pt 0 6pt 0; border-collapse: collapse;}
th {font-weight: bold; text-align: left; padding: 5pt; background-color: #e3edf9;
    border: 0.6pt solid #b6c4d6;}
td {padding: 5pt; border: 0.6pt solid #b6c4d6;}
"""
W_STYLE = {
    Kind.CENTER: ('<w:jc w:val="center"/><w:spacing w:after="60"/>', '<w:sz w:val="22"/>'),
    Kind.TITLE: (
        '<w:spacing w:before="280" w:after="160"/><w:jc w:val="center"/>',
        '<w:b/><w:color w:val="0F3D75"/><w:sz w:val="34"/>',
    ),
    Kind.HEADING: (
        '<w:spacing w:before="260" w:after="80"/>',
        '<w:b/><w:color w:val="0F3D75"/><w:sz w:val="24"/>',
    ),
    Kind.TEXT: ('<w:spacing w:after="100" w:line="300" w:lineRule="auto"/>', '<w:sz w:val="22"/>'),
}
W_FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
W_BORDERS = "".join(
    f'<w:{side} w:val="single" w:sz="4" w:color="B6C4D6"/>'
    for side in ("top", "left", "bottom", "right", "insideH", "insideV")
)
W_TEXT_WIDTH = 9026  # A4 minus one-inch margins, in twentieths of a point


def build_archive(root: Path, *, with_scans: bool = True) -> int:
    """Write every document under ``root``; return how many files were written."""
    if root.exists():
        raise DocSearchError("the showcase folder exists already; nothing was written")
    docs = [doc for doc in DOCS if with_scans or not doc.scanned]
    for doc in docs:
        path = root / doc.path
        path.parent.mkdir(parents=True, exist_ok=True)
        _write(doc, path)
    ledger = root / LEDGER_PATH
    ledger.parent.mkdir(parents=True, exist_ok=True)
    write_workbook(ledger, [SheetSpec("Công nợ", LEDGER_ROWS)])
    return len(docs) + 1


def _write(doc: Doc, path: Path) -> None:
    if path.suffix == ".docx":
        write_docx(doc.blocks, path)
        return
    data = pdf_bytes(doc.blocks)
    path.write_bytes(scan_bytes(data) if doc.scanned else data)


def to_html(blocks: tuple[Block, ...]) -> str:
    """The HTML of one page's blocks (page breaks are handled by the caller)."""
    return "".join(
        _html_table(b) if b.kind is Kind.TABLE else f'<p class="{b.kind}">{escape(b.text)}</p>'
        for b in blocks
    )


def _html_table(block: Block) -> str:
    rows = []
    for index, row in enumerate(block.rows):
        tag = "td" if index else "th"
        rows.append("<tr>" + "".join(f"<{tag}>{escape(c)}</{tag}>" for c in row) + "</tr>")
    return "<table>" + "".join(rows) + "</table>"


def split_pages(blocks: tuple[Block, ...]) -> list[tuple[Block, ...]]:
    """The blocks of each page: ``Kind.PAGE`` starts a new one."""
    pages: list[list[Block]] = [[]]
    for block in blocks:
        if block.kind is Kind.PAGE:
            pages.append([])
        else:
            pages[-1].append(block)
    return [tuple(page) for page in pages]


def pdf_bytes(blocks: tuple[Block, ...]) -> bytes:
    """An A4 PDF with a text layer; a page whose text does not fit is an error."""
    pages = split_pages(blocks)
    doc = pymupdf.open()
    try:
        for number, page_blocks in enumerate(pages, start=1):
            page = doc.new_page(width=PAGE.width, height=PAGE.height)
            spare, _scale = page.insert_htmlbox(
                PAGE + MARGINS,
                to_html(page_blocks),
                css=CSS,
                archive=pymupdf.Archive(str(FONT_DIR)),
                scale_low=1,
            )
            if spare < 0:
                raise DocSearchError(f"showcase page {number} does not fit")
        doc.subset_fonts()
        data: bytes = doc.tobytes(garbage=4, deflate=True)
        return data
    finally:
        doc.close()


def scan_bytes(pdf: bytes) -> bytes:
    """The picture-only copy of ``pdf``, as an office scanner would make it."""
    rng = np.random.default_rng(SCAN_SEED)
    src = pymupdf.open(stream=pdf, filetype="pdf")
    out = pymupdf.open()
    try:
        for index in range(src.page_count):
            page = src[index]
            pix = page.get_pixmap(dpi=SCAN_DPI, colorspace=pymupdf.csGRAY)
            grey = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            buffer = io.BytesIO()
            apply_effects(grey, SCAN_STEPS, rng).save(buffer, "JPEG", quality=88)
            target = out.new_page(width=page.rect.width, height=page.rect.height)
            target.insert_image(target.rect, stream=buffer.getvalue())
        data: bytes = out.tobytes(garbage=3, deflate=True)
        return data
    finally:
        out.close()
        src.close()


def write_docx(blocks: tuple[Block, ...], path: Path) -> None:
    """A Word file with headings, paragraphs and tables."""
    body = "".join(_w_table(b) if b.kind is Kind.TABLE else _w_paragraph(b) for b in blocks)
    section = (
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="680" w:right="1440" '
        'w:bottom="1134" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
    )
    document = f"{XML_HEADER}<w:document {NS_DECL}><w:body>{body}{section}</w:body></w:document>"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", XML_HEADER + CONTENT_TYPES.format(overrides=""))
        package.writestr("_rels/.rels", XML_HEADER + ROOT_RELS)
        package.writestr("word/document.xml", document)


def _w_run(text: str, props: str) -> str:
    return (
        f'<w:r><w:rPr>{W_FONT}{props}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'
    )


def _w_paragraph(block: Block) -> str:
    if block.kind is Kind.PAGE:
        return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    paragraph, run = W_STYLE[block.kind]
    return f"<w:p><w:pPr>{paragraph}</w:pPr>{_w_run(block.text, run)}</w:p>"


def _w_table(block: Block) -> str:
    width = W_TEXT_WIDTH // len(block.rows[0])
    grid = f'<w:gridCol w:w="{width}"/>' * len(block.rows[0])
    rows = "".join(_w_row(row, width, header=not i) for i, row in enumerate(block.rows))
    margins = '<w:tblCellMar><w:left w:w="110" w:type="dxa"/></w:tblCellMar>'
    return (
        f'<w:tbl><w:tblPr><w:tblW w:w="{W_TEXT_WIDTH}" w:type="dxa"/>'
        f"<w:tblBorders>{W_BORDERS}</w:tblBorders>{margins}</w:tblPr>"
        f"<w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>"
    )


def _w_row(row: tuple[str, ...], width: int, *, header: bool) -> str:
    shade = '<w:shd w:val="clear" w:color="auto" w:fill="E3EDF9"/>' if header else ""
    props = '<w:b/><w:sz w:val="22"/>' if header else '<w:sz w:val="22"/>'
    cells = "".join(
        f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shade}</w:tcPr>'
        f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr>{_w_run(cell, props)}</w:p>'
        "</w:tc>"
        for cell in row
    )
    return f"<w:tr>{cells}</w:tr>"
