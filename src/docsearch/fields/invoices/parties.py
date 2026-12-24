"""The parties of an invoice (M15-T13): seller and buyer, each with its name and tax code.

A party heading (``Đơn vị bán hàng``, ``Bên mua hàng``, ``Seller`` ...) owns the labels below it in
its column: the nearest heading above a label, in the same column, owns it. A name label with no
heading above it takes its role from its words ("Tên đơn vị mua hàng" is the buyer's). A name is
the value of its label, or the company line below a bare heading; a name that wraps onto the lines
below is joined (``wrap``), and is check when the join may be wrong. The buyer's person is read
only when there is no organisation. A seller without a seller heading (a letterhead) is the
company line above its tax code, skipping address and contact lines; that name is never sure.
Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import ReadField
from docsearch.domain.preview import WordBox
from docsearch.fields.finders.base import DIGIT_REPAIRED, PERSONAL_ID, repair_digits
from docsearch.fields.finders.party_lines import is_plausible_name
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import InvoiceContext, PageLayout, Reading
from docsearch.fields.invoices.judging import read_field
from docsearch.fields.invoices.lines import (
    NAME_EDGE,
    is_company_line,
    is_contact_line,
    is_name_break,
)
from docsearch.fields.invoices.name_cut import has_open_mark, name_part
from docsearch.fields.invoices.party_columns import (
    BUYER,
    SELLER,
    Heading,
    Owned,
    headings_of,
    owned_labels,
    role_anchors,
)
from docsearch.fields.invoices.wrap import continuation
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage
from docsearch.fields.matching import tokens
from docsearch.text.tax_code import TaxCodeForm, parse_tax_code

NAME_CUT: Final = "name_cut"  # another field or an address may follow the name on its line
NAME_WRAPPED: Final = "name_wrapped"  # the name goes on below: the join may be wrong
LETTERHEAD_LINES: Final = 4  # how far above the tax code the company name is looked for
_CODE_SPLIT_RE: Final = re.compile(r"[:/]")
_MAX_LINE_WORDS: Final = 12  # a name line of a wrapped name is at most this many words


def _name_field(role: str) -> str:
    return names.SELLER_NAME if role == SELLER else names.BUYER_NAME


def _tax_field(role: str) -> str:
    return names.SELLER_TAX_CODE if role == SELLER else names.BUYER_TAX_CODE


def _name_line(cell: LayoutCell) -> bool:
    """A cell that can go on a name: words only, starting with a letter, no figure, no colon."""
    text = cell.text.strip(NAME_EDGE)
    return (
        bool(text)
        and text[0].isalpha()
        and not any(ch.isdigit() or ch == ":" for ch in text)
        and len(text.split()) <= _MAX_LINE_WORDS
        and not is_name_break(text)
    )


def _joined(cells: Sequence[LayoutCell]) -> tuple[str, tuple[WordBox, ...]]:
    words = tuple(word for cell in cells for word in cell.words)
    return " ".join(cell.text for cell in cells), words


def _wraps_clearly(first: LayoutCell, following: LayoutCell) -> bool:
    """True when the next line surely goes on the name: it starts small, or the name ends open."""
    text = first.text.rstrip()
    open_end = tokens(text)[-1:] in (["và"], ["của"], ["cho"], ["tại"]) or text.endswith("-")
    return open_end or following.text[:1].islower()


def _name_reading(
    page: PageLayout, field: str, cell: LayoutCell, label_x: float, *, labelled: bool
) -> Reading | None:
    """A name from a cell and the lines that wrap below it; check when the wrap may be wrong."""
    part, cut = name_part(cell)
    if part is None or ":" in part.text or not is_plausible_name(part.text.strip(NAME_EDGE)):
        return None
    xs = (cell.x0, label_x)
    below = [] if cut else continuation(page, cell, xs, _name_line, max_lines=2)
    doubts: tuple[str, ...] = (NAME_CUT,) if cut or has_open_mark(part) else ()
    if below and not _wraps_clearly(cell, below[0]):
        doubts += (NAME_WRAPPED,)
    value, words = _joined([part, *below])
    return Reading(
        name=field,
        value=value.strip(NAME_EDGE),
        raw=value,
        page=page,
        words=words,
        labelled=labelled,
        doubts=doubts,
    )


def _code_part(text: str) -> str:
    """The part of a tax-code value after its last ":" or "/" ("Tax code: 3822…" gives the code)."""
    return _CODE_SPLIT_RE.split(text)[-1].strip()


def _tax_from_cell(page: PageLayout, field: str, cell: LayoutCell) -> Reading | None:
    """A tax code from a cell, as ``parse_tax_code`` reads it (OCR letters repaired, a doubt)."""
    raw = _code_part(cell.text)
    repaired = repair_digits((raw,))
    if repaired is None or not raw:
        return None
    (clean,), changed = repaired
    tax = parse_tax_code(clean)
    if tax is None:
        return None
    doubts = [DIGIT_REPAIRED] if changed else []
    if tax.form is TaxCodeForm.PERSONAL:
        doubts.append(PERSONAL_ID)
    return Reading(
        name=field,
        value=tax.digits,
        raw=raw,
        page=page,
        words=cell.words,
        agrees=tax.check_ok,
        doubts=tuple(doubts),
    )


def _tax_of_label(page: PageLayout, field: str, item: LabelOnPage) -> Reading | None:
    """The code of a tax label: its value, else the label's own cell ("Mã số thuế / Tax code")."""
    cells = [] if item.value is None else [item.value.cell]
    cells.append(item.cell)
    for cell in cells:
        found = _tax_from_cell(page, field, cell)
        if found is not None:
            return found
    return None


def _heading_names(page: PageLayout, heads: list[Heading]) -> list[Reading]:
    """Names beside a heading, and names of a bare heading when the line below is a company."""
    found: list[Reading] = []
    for head in heads:
        value = head.item.value
        if value is None:
            continue
        if value.below and not is_company_line(value.cell.text):
            continue
        reading = _name_reading(
            page,
            _name_field(head.role),
            value.cell,
            head.item.cell.x0,
            labelled=True,
        )
        if reading is not None:
            found.append(reading)
    return found


def _org_names(page: PageLayout, heads: list[Heading]) -> dict[str, list[Reading]]:
    """Organisation names by role: name labels, then the names beside or below a heading."""
    found: dict[str, list[Reading]] = {SELLER: [], BUYER: []}
    for owned in owned_labels(page, heads, lab.ORG_NAME_LABELS, by_words=True):
        if owned.role is None or owned.item.value is None:
            continue
        reading = _name_reading(
            page,
            _name_field(owned.role),
            owned.item.value.cell,
            owned.item.cell.x0,
            labelled=True,
        )
        if reading is not None:
            found[owned.role].append(reading)
    for reading in _heading_names(page, heads):
        role = SELLER if reading.name == names.SELLER_NAME else BUYER
        found[role].append(reading)
    return found


def _person_names(page: PageLayout, heads: list[Heading]) -> list[Reading]:
    """The buyer's person, from a person label of the buyer."""
    found: list[Reading] = []
    for owned in owned_labels(page, heads, lab.PERSON_LABELS, by_words=True):
        if owned.role != BUYER or owned.item.value is None:
            continue
        reading = _name_reading(
            page, names.BUYER_NAME, owned.item.value.cell, owned.item.cell.x0, labelled=True
        )
        if reading is not None:
            found.append(reading)
    return found


def _tax_codes(
    page: PageLayout, anchors: list[Heading], heads: list[Heading]
) -> tuple[dict[str, list[Reading]], list[Owned]]:
    """Tax codes by role, and the tax-code labels that no heading owns."""
    found: dict[str, list[Reading]] = {SELLER: [], BUYER: []}
    orphans: list[Owned] = []
    for owned in owned_labels(page, anchors, lab.TAX_LABELS, by_words=False, headings=heads):
        if owned.role is None:
            orphans.append(owned)
            continue
        reading = _tax_of_label(page, _tax_field(owned.role), owned.item)
        if reading is not None:
            found[owned.role].append(reading)
    return found, orphans


def _overlaps(first: LayoutCell, second: LayoutCell) -> bool:
    return second.x0 < first.x1 and first.x0 < second.x1


def _company_above(page: PageLayout, cell: LayoutCell) -> LayoutCell | None:
    """The company line nearest above ``cell`` (within LETTERHEAD_LINES lines); address, phone and
    other lines are skipped, so they never become the name."""
    above = sorted(
        (other for other in page.cells if other.y1 <= cell.y0 and _overlaps(other, cell)),
        key=lambda other: other.y1,
        reverse=True,
    )[:LETTERHEAD_LINES]
    for other in above:
        if not is_contact_line(other.text) and is_company_line(other.text):
            return other
    return None


def _letterhead(
    page: PageLayout, heads: list[Heading], orphans: list[Owned]
) -> tuple[list[Reading], list[Reading]]:
    """The seller's tax code and company name when no seller heading exists: the first unowned tax
    code above the buyer block, and the company line above it (never sure: a position)."""
    buyer_tops = [head.item.cell.y0 for head in heads if head.role == BUYER]
    limit = min(buyer_tops, default=float("inf"))
    for owned in orphans:
        if owned.item.cell.y0 >= limit:
            continue
        tax = _tax_of_label(page, names.SELLER_TAX_CODE, owned.item)
        if tax is None:
            continue
        company = _company_above(page, owned.item.cell)
        if company is None:
            return [tax], []
        name = _name_reading(page, names.SELLER_NAME, company, company.x0, labelled=False)
        return [tax], ([] if name is None else [name])
    return [], []


def _page_readings(page: PageLayout) -> dict[str, list[Reading]]:
    """Every reading of the parties of one page, by field name, in the order of the page."""
    heads = headings_of(page)
    org = _org_names(page, heads)
    taxes, orphans = _tax_codes(page, heads + role_anchors(page), heads)
    readings: dict[str, list[Reading]] = {
        names.SELLER_NAME: org[SELLER],
        names.SELLER_TAX_CODE: taxes[SELLER],
        names.BUYER_NAME: org[BUYER] or _person_names(page, heads),
        names.BUYER_TAX_CODE: taxes[BUYER],
    }
    if not any(head.role == SELLER for head in heads):
        tax, name = _letterhead(page, heads, orphans)
        readings[names.SELLER_TAX_CODE] += tax
        readings[names.SELLER_NAME] += name
    return readings


def read_parties(ctx: InvoiceContext, limit: float) -> list[ReadField]:
    """Seller name, seller tax code, buyer name and buyer tax code (page 1 only)."""
    page = ctx.first()
    if page is None:
        return []
    readings = _page_readings(page)
    fields = (
        names.SELLER_NAME,
        names.SELLER_TAX_CODE,
        names.BUYER_NAME,
        names.BUYER_TAX_CODE,
    )
    found = [read_field(field, readings[field], ctx.source, limit) for field in fields]
    return [item for item in found if item is not None]
