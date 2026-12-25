"""Recognition of an invoice without XML (M15-T13), from the page text alone. Pure, no I/O.

An invoice has a title on page 1, above its item table: "hóa đơn" (then only words of a title such
as "giá trị gia tăng", "bán hàng") or "(VAT) invoice" or "invoice" on a line of its own. The title
may share its line with a company name before it (OCR joins the columns) or with a sign of the
invoice after it ("Ký hiệu: 1C26TAA"); any other words before or after it are not a title, so a
sentence that mentions an invoice is none. The title needs at least two other signs on page 1: a
tax-code label, an invoice serial, a seller or buyer label, the table heading, or a total label.
A receipt, a request, a quotation or a delivery note has another title, so it is not claimed.
Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.heading import has_serial
from docsearch.fields.invoices.lines import (
    is_capitals,
    is_company_line,
    is_table_heading,
    is_title_prefix,
    is_title_word,
    names_paper,
    starts_with_paper,
    unspaced,
)
from docsearch.fields.matching import fold, phrase_hits
from docsearch.fields.titles import page_lines

TITLE_LINES: Final = 40  # title lines looked at above the item table
TITLE_TAIL_MAX: Final = 8
MIN_SIGNS: Final = 2
STRICT_SIGNS: Final = 5  # of six strict signs, when page 1 has no title word at all
_LABEL_TAIL: Final = r"\s*(?:\([^)]*\)\s*)?:\s*"
_SERIAL_VALUE_RE: Final = re.compile(
    _LABEL_TAIL + r"(?:[1-9]?[A-Z]\d{2}[A-Z]{2,3}\b|[A-Z]{1,2}/\d{2}[A-Z]\b)"
)
_TAX_VALUE_RE: Final = re.compile(_LABEL_TAIL + r"\d{10}")
_NUMBER_VALUE_RE: Final = re.compile(_LABEL_TAIL + r"\d{1,8}\b")
_AMOUNT_VALUE_RE: Final = re.compile(_LABEL_TAIL + r"\d{1,3}(?:[.,]\d{3})+")
_NOT_TITLE_END: Final = (".", ",", ";", ":")
_PREFIX_JUNK: Final = " .:-*|"
# The title kind with its space lost in OCR ("HOAĐƠN"), as the words are read from a scan.
_TITLE_PHRASES: Final[tuple[str, ...]] = (
    lab.TITLE_KIND,
    lab.TITLE_KIND_EN,
    lab.TITLE_KIND_ONLY,
    lab.TITLE_KIND.replace(" ", ""),
)
LOGO_MAX_LETTERS: Final = 6  # a logo or brand mark before the title: one word of this many letters
# A label of a sign of the invoice, then its colon (or a bracket and a colon): the title's line
# goes on with a field, never with a sentence that mentions a number.
_SIGN_START_RE: Final = re.compile(
    r"^(?:"
    + "|".join(
        re.escape(fold(item)) for item in sorted(lab.TITLE_SIGN_LABELS, key=len, reverse=True)
    )
    + r")\s*(?:\([^)]*\))?\s*(?::|\d{4})"
)


def _rest_ok(rest: str) -> bool:
    """True when the words after the title kind are title words, then nothing or a sign's label."""
    words = fold(rest).lstrip(_PREFIX_JUNK).split()
    tail = 0
    while tail < len(words) and tail < TITLE_TAIL_MAX and is_title_word(words[tail]):
        tail += 1
    remainder = " ".join(words[tail:])
    return remainder == "" or _SIGN_START_RE.match(remainder) is not None


# Words that stand before "hóa đơn" in a sentence or a heading ("Kèm hóa đơn", "Số hóa đơn"): none
# of them is a logo, so a title line that starts with one of them is no title (compared folded).
_TITLE_BEFORE_WORDS: Final = (
    "kèm theo hủy trả số mẫu gửi xuất nhận lập thay hoàn tra sao cho của từ bản phát tạo "
    "xóa sửa in đổi lưu loại ngày các tổng thu chi nợ mua bán nhập trình duyệt kê ký về "
    "và trên với đã giữ gồm cấp giao chuyển những một mỗi khi nếu có không chưa"
)
_TITLE_BEFORE_FOLDED: Final = frozenset(fold(_TITLE_BEFORE_WORDS).split())


def _is_logo_word(prefix: str, title_in_capitals: bool) -> bool:
    """True when the words before a title are one short word: a logo or a brand mark, which OCR
    reads as a word of its own ("LOGO", "LOCO", "cco"). Only a title written in capitals counts
    (a sentence "Kèm hóa đơn" does not), and a word that stands before the title in sentences
    ("KÈM HÓA ĐƠN") is no logo."""
    return (
        title_in_capitals
        and prefix.isalpha()
        and 2 <= len(prefix) <= LOGO_MAX_LETTERS
        and fold(prefix) not in _TITLE_BEFORE_FOLDED
    )


def _title_in_text(line: str) -> bool:
    for _phrase, start, end in phrase_hits(line, _TITLE_PHRASES):
        prefix = line[:start].strip(_PREFIX_JUNK)
        if prefix and not (
            is_company_line(prefix)
            or is_title_prefix(prefix)
            or _is_logo_word(prefix, line[start:end].isupper())
        ):
            continue
        if names_paper(line[:start]):
            continue
        rest = line[end:]
        if rest.strip() == "" and line.rstrip().endswith(_NOT_TITLE_END):
            continue
        if _rest_ok(rest):
            return True
    return False


def _title_in(line: str) -> bool:
    """True when the line holds an invoice title: the kind, with an allowed prefix and rest. A
    title with its letters spaced out ("H Ó A  Đ Ơ N") is read as the joined word."""
    return _title_in_text(line) or _title_in_text(unspaced(line))


def _title_lines(page: PageText) -> list[str]:
    """The lines of page 1 above the item table (at most ``TITLE_LINES``)."""
    lines: list[str] = []
    for raw in page_lines(page):
        if is_table_heading(raw) or len(lines) == TITLE_LINES:
            break
        lines.append(raw)
    return lines


def _is_paper_title(raw: str) -> bool:
    """A title of another paper: capitals, the paper's word first, and no stop at its end."""
    return starts_with_paper(raw) and is_capitals(raw) and not raw.rstrip().endswith(_NOT_TITLE_END)


def _has_title(page: PageText) -> bool:
    """True when an invoice title stands above the table, with no other paper's title before it.
    A field, an address or a note above the title does not stop the search."""
    for raw in _title_lines(page):
        if _title_in(raw):
            return True
        if _is_paper_title(raw):
            return False
    return False


def _paper_title_above(page: PageText) -> bool:
    """True when a line above the table is another paper's title (a capitals line that names
    another paper, or a paper title line)."""
    return any(
        _is_paper_title(raw) or (is_capitals(raw) and names_paper(raw))
        for raw in _title_lines(page)
    )


def _mentions_invoice(raw: str) -> bool:
    """True when the line names an invoice in a sentence; "Số hóa đơn: …" is a field, not one."""
    return any(
        not raw[end:].lstrip().startswith(":")
        for _phrase, _start, end in phrase_hits(raw, _TITLE_PHRASES)
    )


def _names_invoice(page: PageText) -> bool:
    return any(_mentions_invoice(raw) for raw in _title_lines(page))


def _labelled(lines: Sequence[str], labels: Sequence[str], value: re.Pattern[str]) -> bool:
    """True when a label of ``labels`` stands on a line and its colon is followed by ``value``."""
    for line in lines:
        for _phrase, _start, end in phrase_hits(line, labels):
            if value.match(line, end) is not None:
                return True
    return False


def _strict_signs(page: PageText) -> int:
    """How many of six strict signs page 1 holds, each with its value: serial, number, tax code,
    seller, buyer, total. A page with no title needs five of them."""
    lines = page_lines(page)
    kinds = (
        _labelled(lines, lab.SERIAL_LABELS, _SERIAL_VALUE_RE),
        _labelled(lines, lab.NUMBER_LABELS, _NUMBER_VALUE_RE),
        _labelled(lines, lab.TAX_LABELS, _TAX_VALUE_RE),
        _has_label(lines, lab.SELLER_LABELS),
        _has_label(lines, lab.BUYER_LABELS),
        _labelled(lines, lab.TOTAL_LABELS, _AMOUNT_VALUE_RE),
    )
    return sum(kinds)


def _has_label(lines: Sequence[str], phrases: Sequence[str]) -> bool:
    return any(next(phrase_hits(line, phrases), None) is not None for line in lines)


def _sign_count(page: PageText) -> int:
    """How many of the five kinds of invoice sign are on page 1."""
    lines = page_lines(page)
    kinds = (
        _has_label(lines, lab.TAX_LABELS),
        has_serial(page.text),
        _has_label(lines, lab.SIGN_PARTY_LABELS),
        any(is_table_heading(raw) for raw in lines),
        _has_label(lines, lab.SIGN_TOTAL_LABELS),
    )
    return sum(kinds)


def is_invoice(doc: DocumentText) -> bool:
    """True when page 1 of ``doc`` has an invoice title and at least two other invoice signs; or,
    with no title word and no other paper's title, five of the six strict signs."""
    if not doc.pages or doc.pages[0].number != 1:
        return False
    page = doc.pages[0]
    if _has_title(page):
        return _sign_count(page) >= MIN_SIGNS
    if _paper_title_above(page) or _names_invoice(page):
        return False
    return _strict_signs(page) >= STRICT_SIGNS
