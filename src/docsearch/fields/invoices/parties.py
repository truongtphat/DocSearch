"""The parties of an invoice (M15-T13): seller and buyer, each with its name and tax code.

A party heading (``Đơn vị bán hàng``, ``Bên mua hàng``, ``Seller`` ...) owns the labels below it in
its column: the nearest heading above a label, in the same column, owns it. A name label with no
heading above it takes its role from its words ("Tên đơn vị mua hàng" is the buyer's). A name is
the value of its label, or the company line below a bare heading; a name that wraps onto the lines
below is joined (``party_names``), and is check when the join may be wrong. The buyer's person is
read only when there is no organisation. A seller without a seller heading (a letterhead) is the
company line above its tax code (``party_letterhead``); that name is never sure. Pure, no I/O.
Never log the text passed in.
"""

from __future__ import annotations

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import ReadField
from docsearch.fields.finders.base import NAME_CUT
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import InvoiceContext, PageLayout, Reading
from docsearch.fields.invoices.judging import read_field
from docsearch.fields.invoices.lines import is_company_line
from docsearch.fields.invoices.party_codes import tax_of_label
from docsearch.fields.invoices.party_columns import (
    BUYER,
    SELLER,
    Heading,
    Owned,
    headings_of,
    owned_labels,
    person_anchors,
    role_anchors,
)
from docsearch.fields.invoices.party_letterhead import LETTERHEAD_LINES, buyer_block, letterhead
from docsearch.fields.invoices.party_names import NAME_WRAPPED, name_reading

__all__ = [
    "LETTERHEAD_LINES",
    "NAME_CUT",
    "NAME_WRAPPED",
    "read_parties",
]


def _name_field(role: str) -> str:
    return names.SELLER_NAME if role == SELLER else names.BUYER_NAME


def _tax_field(role: str) -> str:
    return names.SELLER_TAX_CODE if role == SELLER else names.BUYER_TAX_CODE


def _heading_names(page: PageLayout, heads: list[Heading]) -> list[Reading]:
    """Names beside a heading, and names of a bare heading when the line below is a company."""
    found: list[Reading] = []
    for head in heads:
        value = head.item.value
        if value is None:
            continue
        if value.below and not is_company_line(value.cell.text):
            continue
        reading = name_reading(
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
    owners = heads + person_anchors(page)
    for owned in owned_labels(page, owners, lab.ORG_NAME_LABELS, by_words=True):
        if owned.role is None or owned.item.value is None:
            continue
        reading = name_reading(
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
        reading = name_reading(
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
        reading = tax_of_label(page, _tax_field(owned.role), owned.item)
        if reading is not None:
            found[owned.role].append(reading)
    return found, orphans


def _page_readings(page: PageLayout) -> dict[str, list[Reading]]:
    """Every reading of the parties of one page, by field name, in the order of the page."""
    heads = headings_of(page)
    org = _org_names(page, heads)
    anchors = heads + role_anchors(page) + person_anchors(page)
    taxes, orphans = _tax_codes(page, anchors, heads)
    readings: dict[str, list[Reading]] = {
        names.SELLER_NAME: org[SELLER],
        names.SELLER_TAX_CODE: taxes[SELLER],
        names.BUYER_NAME: org[BUYER] or _person_names(page, heads),
        names.BUYER_TAX_CODE: taxes[BUYER],
    }
    if not any(head.role == SELLER for head in heads):
        tax, name = letterhead(page, heads, orphans)
        readings[names.SELLER_TAX_CODE] += tax
        readings[names.SELLER_NAME] += name
        for reading in buyer_block(page, heads, orphans):
            readings[reading.name].append(reading)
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
