"""The seller of a letterhead invoice (M15-T30, split of parties.py): the company above its code."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.fields.invoices.context import PageLayout, Reading
from docsearch.fields.invoices.labels import BUYER_BLOCK_LABELS
from docsearch.fields.invoices.lines import is_company_line, is_contact_line
from docsearch.fields.invoices.party_codes import tax_of_label
from docsearch.fields.invoices.party_columns import BUYER, Heading, Owned
from docsearch.fields.invoices.party_names import name_reading
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage

LETTERHEAD_LINES: Final = 4  # how far above the tax code the company name is looked for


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


def _seller_orphan(
    page: PageLayout, heads: list[Heading], orphans: list[Owned]
) -> tuple[Owned, Reading] | None:
    """The first unowned tax code above the buyer block, with its reading (None if none)."""
    buyer_tops = [head.item.cell.y0 for head in heads if head.role == BUYER]
    limit = min(buyer_tops, default=float("inf"))
    for owned in orphans:
        if owned.item.cell.y0 >= limit:
            continue
        tax = tax_of_label(page, names.SELLER_TAX_CODE, owned.item)
        if tax is not None:
            return owned, tax
    return None


def letterhead(
    page: PageLayout, heads: list[Heading], orphans: list[Owned]
) -> tuple[list[Reading], list[Reading]]:
    """The seller's tax code and company name when no seller heading exists: the first unowned tax
    code above the buyer block, and the company line above it (never sure: a position)."""
    found = _seller_orphan(page, heads, orphans)
    if found is None:
        return [], []
    owned, tax = found
    company = _company_above(page, owned.item.cell)
    if company is None:
        return [tax], []
    name = name_reading(page, names.SELLER_NAME, company, company.x0, labelled=False)
    return [tax], ([] if name is None else [name])


def _code_below(page: PageLayout, block: LabelOnPage, orphans: list[Owned]) -> Reading | None:
    """The first unowned buyer tax code below the neutral label."""
    for owned in orphans:
        if owned.item.cell.y0 >= block.cell.y1:
            code = tax_of_label(page, names.BUYER_TAX_CODE, owned.item)
            if code is not None:
                return code
    return None


def buyer_block(page: PageLayout, heads: list[Heading], orphans: list[Owned]) -> list[Reading]:
    """The buyer's name and code in a block that a neutral label ("Tên đơn vị") starts below a
    seller letterhead with its own tax code. Sure only when both parts are there and one block
    stands on the page; otherwise they are check."""
    found = _seller_orphan(page, heads, orphans)
    if found is None or any(head.role == BUYER for head in heads):
        return []
    seller_owned = found[0]
    blocks = [
        item
        for item in page.occurrences(BUYER_BLOCK_LABELS)
        if item.value is not None
        and page.in_heading(item.cell)
        and item.cell.y0 >= seller_owned.item.cell.y1
    ]
    if not blocks:
        return []
    block = blocks[0]
    if block.value is None:
        return []
    code = _code_below(page, block, orphans)
    name = name_reading(page, names.BUYER_NAME, block.value.cell, block.cell.x0, labelled=True)
    readings = [reading for reading in (name, code) if reading is not None]
    sure = len(blocks) == 1 and len(readings) == 2
    return readings if sure else [replace(reading, labelled=False) for reading in readings]
