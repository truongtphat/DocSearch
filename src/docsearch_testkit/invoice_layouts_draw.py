"""Renderer of the tuning invoice looks (M15-T19): one ``Look`` per family, drawn from a config.

``render`` takes a look, the drawn invoice, the random generator (for the values that are not
invoice fields) and, for the old paper form, the form and serial printed on it. It places the
title, the form numbers, the date, the parties (``invoice_parties``), the item table and the
figures and closing parts (``invoice_totals``). The values come from the draft invoice and are
never changed here. Held-out and gate layouts do not use this module.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch.domain.invoice import EInvoice
from docsearch_testkit.field_truth import (
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
)
from docsearch_testkit.invoice_content import (
    date_slash,
    date_words,
    date_words_bilingual,
    without_zeros,
)
from docsearch_testkit.invoice_look import Extras, Look
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, PageDraft, text_width
from docsearch_testkit.invoice_parties import parties
from docsearch_testkit.invoice_parts import (
    DEFAULT_COLUMNS,
    NO_UNIT_COLUMNS,
    ROW_PT,
    TABLE_PT,
    Columns,
    inline,
    item_rows,
    table_header,
)
from docsearch_testkit.invoice_totals import closing, draw_extras, totals
from docsearch_testkit.invoice_wordings import COLUMN_NUMBERS, Words
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

IdPieces = tuple[FieldPiece, FieldPiece, FieldPiece]
TITLE_PT: Final = 12.0
TITLE_Y: Final = 84.0
SUB_TITLE_GAP: Final = 18.0
DATE_Y: Final = 104.0
IDS_Y: Final = 126.0
PARTY_GAP: Final = 10.0
SECOND_PAGE_TOP: Final = 100.0
RIGHT_EDGE: Final = float(PAGE_RECT.width - MARGIN)
BOX_PAD: Final = 12.0
RULE_OFFSET: Final = 4.5
ID_RIGHT_X: Final = 340.0
ID_MIDDLE_X: Final = 200.0
ID_JOINED_NUMBER_X: Final = 250.0
IDS_BOX_X: Final = 350.0
BILINGUAL_DATE_LABEL: Final = "Ngày (Date): "


def _center(
    page: PageBuilder, baseline: float, text: str, *fields: FieldPiece, size: float
) -> None:
    """Place ``text`` centred on the page width."""
    x = (PAGE_RECT.width - text_width(text, size)) / 2
    page.text(x, baseline, text, *fields, size=size)


def _pieces(
    look: Look, inv: EInvoice, paper: tuple[str, str] | None
) -> tuple[FieldPiece, FieldPiece, FieldPiece]:
    """The form, serial and number as printed, with the field of each."""
    form, serial = paper if paper is not None else (inv.form, inv.serial)
    number = inv.number if look.zeros else without_zeros(inv.number)
    return (
        FieldPiece(INVOICE_FORM, form, form),
        FieldPiece(INVOICE_SERIAL, serial, serial),
        FieldPiece(INVOICE_NUMBER, number, number),
    )


def _joined_text(label: str, form: FieldPiece, serial: FieldPiece) -> str:
    return f"{label} {form.raw}{serial.raw}"


def _draw_ids_line(
    page: PageBuilder, look: Look, words: Words, pieces: IdPieces, top: float
) -> None:
    form, serial, number = pieces
    if look.joined_serial:
        text = _joined_text(words.serial, form, serial)
        page.text(MARGIN, top, text, form, serial, size=BODY_PT)
        inline(page, ID_MIDDLE_X + 40.0, top, words.number, number)
        return
    inline(page, MARGIN, top, words.form, form)
    inline(page, ID_MIDDLE_X, top, words.serial, serial)
    inline(page, ID_RIGHT_X, top, words.number, number)


def _draw_ids_stacked(
    page: PageBuilder, look: Look, words: Words, pieces: IdPieces, top: float
) -> float:
    form, serial, number = pieces
    rows: tuple[tuple[str, tuple[FieldPiece, ...]], ...]
    if look.joined_serial:
        text = _joined_text(words.serial, form, serial)
        rows = ((text, (form, serial)), (f"{words.number} {number.raw}", (number,)))
    else:
        rows = (
            (f"{words.form} {form.raw}", (form,)),
            (f"{words.serial} {serial.raw}", (serial,)),
            (f"{words.number} {number.raw}", (number,)),
        )
    cursor = top
    for text, fields in rows:
        page.text(RIGHT_EDGE - text_width(text, BODY_PT), cursor, text, *fields, size=BODY_PT)
        cursor += ROW_PT
    return cursor


def _draw_ids_box(
    page: PageBuilder, look: Look, words: Words, pieces: IdPieces, top: float
) -> float:
    form, serial, number = pieces
    page.box(ID_RIGHT_X, top - BOX_PAD, RIGHT_EDGE, top + 3 * ROW_PT)
    if look.joined_serial:
        page.text(IDS_BOX_X, top, _joined_text(words.serial, form, serial), form, serial)
    else:
        inline(page, IDS_BOX_X, top, words.form, form)
        inline(page, IDS_BOX_X, top + ROW_PT, words.serial, serial)
    inline(page, IDS_BOX_X, top + 2 * ROW_PT, words.number, number)
    return top + 4 * ROW_PT


def _draw_ids(
    page: PageBuilder,
    look: Look,
    words: Words,
    inv: EInvoice,
    *,
    paper: tuple[str, str] | None,
    top: float,
) -> float:
    """The form, serial and number; returns the next free height."""
    pieces = _pieces(look, inv, paper)
    if look.ids == "line":
        _draw_ids_line(page, look, words, pieces, top)
        return top + ROW_PT
    if look.ids == "stacked":
        return _draw_ids_stacked(page, look, words, pieces, top)
    return _draw_ids_box(page, look, words, pieces, top)


def _date_line(look: Look, words: Words, inv: EInvoice) -> tuple[str, FieldPiece]:
    """The issue date as written and the field piece whose passage it is."""
    day = inv.issue_date
    if look.date == "words":
        text = date_words(day)
        return text, FieldPiece(ISSUE_DATE, day, text)
    if look.date == "words_bilingual":
        text = date_words_bilingual(day)
        return text, FieldPiece(ISSUE_DATE, day, text)
    slash = date_slash(day)
    if look.date == "bilingual":
        return f"{BILINGUAL_DATE_LABEL}{slash}", FieldPiece(ISSUE_DATE, day, slash)
    label = f"{words.date_label} " if words.date_label else ""
    return f"{label}{slash}", FieldPiece(ISSUE_DATE, day, slash)


def _table(page: PageBuilder, look: Look, words: Words, inv: EInvoice, top: float) -> float:
    """Heading, an optional row of column numbers and the item rows; returns the baseline
    below the last row."""
    cols: Columns = DEFAULT_COLUMNS if look.unit_column else NO_UNIT_COLUMNS
    head = look.head if look.unit_column else tuple(h for i, h in enumerate(look.head) if i != 2)
    below = table_header(page, top, cols, head, right=look.numbers_right)
    if look.column_numbers:
        page.text(cols.no, below, COLUMN_NUMBERS, size=TABLE_PT)
        below += ROW_PT
    elif look.boxed:
        page.rule(MARGIN, top + RULE_OFFSET, RIGHT_EDGE)
    return item_rows(page, below, inv.lines, look.style, cols, right=look.numbers_right)


def _title(page: PageBuilder, words: Words) -> float:
    """The title (and a second title line when the look has one); returns the offset of the
    lines below it."""
    _center(page, TITLE_Y, words.title, size=TITLE_PT)
    if not words.title2:
        return 0.0
    _center(page, TITLE_Y + SUB_TITLE_GAP, words.title2, size=BODY_PT)
    return SUB_TITLE_GAP


def _last_page(page: PageBuilder, look: Look, inv: EInvoice, extras: Extras, top: float) -> None:
    """The figures and the closing parts, on the page where they stand."""
    cursor = totals(page, look, inv, top)
    closing(page, look, inv, extras, cursor + ROW_PT)


def render(
    look: Look,
    inv: EInvoice,
    rng: random.Random,
    paper: tuple[str, str] | None = None,
) -> tuple[PageDraft, ...]:
    """Draw ``inv`` with ``look``: one page, or two when the totals go on the second."""
    words = look.words
    extras = draw_extras(look, inv, rng)
    first = PageBuilder()
    shift = _title(first, words)
    date_text, date_piece = _date_line(look, words, inv)
    _center(first, DATE_Y + shift, date_text, date_piece, size=BODY_PT)
    top = _draw_ids(
        first, look, words, inv, paper=paper if look.old_form else None, top=IDS_Y + shift
    )
    top = parties(first, look, inv, extras, top + PARTY_GAP)
    bottom = _table(first, look, words, inv, top + PARTY_GAP)
    if not look.two_pages:
        _last_page(first, look, inv, extras, bottom + PARTY_GAP)
        return (first.build(),)
    second = PageBuilder()
    _last_page(second, look, inv, extras, SECOND_PAGE_TOP)
    return (first.build(), second.build())
