"""Synthetic pages with word boxes for the invoice reader tests (M15-T13).

A page is a list of rows; a row is a list of cells ``(text, x0)``. Each cell is laid out as one
run of words on one line, so the layout sees the cells the test asks for. Every word gets the
same confidence (None: a text layer). Nothing here is a real document; the text is invented.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import ReadField, RecordSource
from docsearch.domain.preview import WordBox
from docsearch.fields.base import DocumentText, PageText, PageWords, WordSource
from docsearch.fields.invoices import InvoiceReader

Cell = tuple[str, float]
Row = Sequence[Cell]

ROW_TOP: Final = 40.0
ROW_STEP: Final = 16.0
WORD_HEIGHT: Final = 10.0
CHAR_WIDTH: Final = 5.0
SPACE_WIDTH: Final = 3.0
PAGE_WIDTH: Final = 595.0
PAGE_HEIGHT: Final = 842.0


def _cell_words(text: str, x0: float, y0: float, confidence: float | None) -> tuple[WordBox, ...]:
    """The word boxes of one cell: its words in a run from ``x0`` on the line at ``y0``."""
    boxes: list[WordBox] = []
    x = x0
    for word in text.split():
        width = CHAR_WIDTH * len(word)
        boxes.append(
            WordBox(
                text=word,
                x0=x,
                y0=y0,
                x1=x + width,
                y1=y0 + WORD_HEIGHT,
                confidence=confidence,
            )
        )
        x += width + SPACE_WIDTH
    return tuple(boxes)


def page_of(
    rows: Sequence[Row], *, number: int = 1, confidence: float | None = None
) -> tuple[PageText, PageWords]:
    """One page: its text (cells joined by one space, rows by new lines) and its word boxes."""
    lines: list[str] = []
    words: list[WordBox] = []
    for index, row in enumerate(rows):
        y0 = ROW_TOP + index * ROW_STEP
        lines.append(" ".join(text for text, _x in row))
        for text, x0 in row:
            words.extend(_cell_words(text, x0, y0, confidence))
    text = PageText(number=number, text="\n".join(lines))
    page = PageWords(
        number=number,
        words=tuple(words),
        width_pt=PAGE_WIDTH,
        height_pt=PAGE_HEIGHT,
    )
    return text, page


def document_of(
    *pages: Sequence[Row], source: RecordSource = RecordSource.TEXT, confidence: float | None = None
) -> DocumentText:
    """A document of the given pages (rows each), with the word boxes of every page."""
    built = [
        page_of(rows, number=index, confidence=confidence)
        for index, rows in enumerate(pages, start=1)
    ]
    return DocumentText(
        source=source,
        pages=tuple(text for text, _words in built),
        words=tuple(words for _text, words in built),
    )


def word_source_of(doc: DocumentText) -> WordSource:
    """The word source that gives the boxes of ``doc`` (what the registry asks a reader for)."""
    by_number = {page.number: page for page in doc.words}

    def source(numbers: tuple[int, ...]) -> tuple[PageWords, ...]:
        return tuple(by_number[number] for number in numbers)

    return source


SAMPLE_INVOICE: Final[tuple[tuple[Row, ...], ...]] = (
    (
        [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)],
        [("Ký hiệu hóa đơn: C26TLM", 50)],
        [("Số hóa đơn: 00000032", 50)],
        [("Ngày hóa đơn: 01/04/2026", 300)],
        [("Mẫu số: 1", 50)],
        [("Bên bán hàng:", 50), ("Bên mua hàng:", 300)],
        [("Tên đơn vị bán: Công ty TNHH Tư vấn Hạt Giống Mẫu", 50)],
        [("Mã số thuế: 0101234567", 50)],
        [("Tên đơn vị: Công ty TNHH Dịch vụ Suối Bạc Mẫu", 300)],
        [("Mã số thuế: 0109876543", 300)],
        [("STT Tên hàng hóa, dịch vụ", 50), ("Thành tiền", 400)],
        [("1 Hàng hóa mẫu", 50), ("100.000", 400)],
        [("Cộng tiền hàng: 100.000 đồng", 300)],
        [("Tiền thuế GTGT: 10.000 đồng", 300)],
        [("Tổng cộng thanh toán: 110.000 đồng", 300)],
        [("Số tiền viết bằng chữ: Một trăm mười nghìn đồng chẵn", 50)],
    ),
)
# The row of the sample page that gives each field, and the left edge of its cell.
SAMPLE_FIELD_ROWS: Final[dict[str, tuple[int, float]]] = {
    "invoice_serial": (1, 50.0),
    "invoice_number": (2, 50.0),
    "issue_date": (3, 300.0),
    "invoice_form": (4, 50.0),
    "seller_name": (6, 50.0),
    "seller_tax_code": (7, 50.0),
    "buyer_name": (8, 300.0),
    "buyer_tax_code": (9, 300.0),
    "subtotal": (12, 300.0),
    "vat_total": (13, 300.0),
    "total": (14, 300.0),
    "amount_in_words": (15, 50.0),
}
# The values the sample page gives, by field (its currency comes from the marker "đồng").
SAMPLE_VALUES: Final[dict[str, object]] = {
    "invoice_form": "1",
    "invoice_serial": "C26TLM",
    "invoice_number": "00000032",
    "issue_date": date(2026, 4, 1),
    "seller_name": "Công ty TNHH Tư vấn Hạt Giống Mẫu",
    "seller_tax_code": "0101234567",
    "buyer_name": "Công ty TNHH Dịch vụ Suối Bạc Mẫu",
    "buyer_tax_code": "0109876543",
    "subtotal": Decimal("100000"),
    "vat_total": Decimal("10000"),
    "total": Decimal("110000"),
    "currency": "VND",
    "amount_in_words": "Một trăm mười nghìn đồng chẵn",
}


def replaced_row(rows: Sequence[Row], label: str, new_rows: Sequence[Row]) -> list[Row]:
    """The rows with the row that starts with ``label`` replaced by ``new_rows``."""
    out: list[Row] = []
    for row in rows:
        if row and row[0][0].startswith(label):
            out.extend(new_rows)
        else:
            out.append(row)
    return out


def fields_of(doc: DocumentText) -> dict[str, ReadField]:
    """The fields the invoice reader reads from ``doc``, by name (names are unique per reader)."""
    return {item.name: item for item in InvoiceReader().read(doc)}
