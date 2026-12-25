"""The columns of a party page (M15-T13): which party heading or name label owns a label or a cell.

A party heading (``Đơn vị bán hàng``, ``Bên mua hàng`` ...) owns the labels below it in its column:
the nearest heading above a label, in the same column, owns it. A column starts at the left edge of
its heading and ends at the nearest party heading to its right that stands above the cell, so two
columns of a page are two blocks. A name label whose words name a role ("Tên đơn vị mua hàng") is
an anchor too: it owns what stands below it. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import PageLayout
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage
from docsearch.fields.matching import contains_words, fold

SELLER: Final = "seller"
BUYER: Final = "buyer"
_NEAR: Final = 1.0  # a tolerance in word heights, as the layout uses


@dataclass(frozen=True, slots=True)
class Heading:
    """A party heading above the table: its role and its label."""

    role: str
    item: LabelOnPage


@dataclass(frozen=True, slots=True)
class Owned:
    """A label above the table with its role (None: no owner and no role in its words)."""

    role: str | None
    item: LabelOnPage


SIGNATURE_HINT: Final = "(ky"  # the hint "(Ký, ghi rõ họ tên)" under a signature heading


def _is_signature(item: LabelOnPage) -> bool:
    """True for a signature heading: the signing hint stands in the value's cell below it."""
    value = item.value
    return value is not None and value.below and fold(value.cell.text).startswith(SIGNATURE_HINT)


def headings_of(page: PageLayout) -> list[Heading]:
    """The party headings above the table, in reading order. A signature heading is no heading."""
    found = [Heading(SELLER, item) for item in page.occurrences(lab.SELLER_LABELS)]
    found += [Heading(BUYER, item) for item in page.occurrences(lab.BUYER_LABELS)]
    found = [head for head in found if page.in_heading(head.item.cell)]
    found = [head for head in found if not _is_signature(head.item)]
    return sorted(found, key=lambda head: (head.item.cell.y0, head.item.cell.x0))


def _unit(cell: LayoutCell) -> float:
    return max(cell.y1 - cell.y0, 1.0)


def _in_column(headings: list[Heading], anchor: Heading, cell: LayoutCell) -> bool:
    """True when ``cell`` lies in the column of ``anchor``: from its left edge up to the nearest
    party heading that stands to its right and above the cell."""
    own = anchor.item.cell
    unit = _unit(own)
    right = min(
        (
            other.item.cell.x0 - unit
            for other in headings
            if other.item.cell.x0 > own.x0 + unit and other.item.cell.y0 <= cell.y0
        ),
        default=float("inf"),
    )
    return own.x0 - unit <= cell.x0 < right


def owner_of(anchors: list[Heading], headings: list[Heading], cell: LayoutCell) -> str | None:
    """The role of the nearest anchor above ``cell`` in its column, or None when none owns it."""
    limit = cell.y0 + _unit(cell)
    above = [
        anchor
        for anchor in anchors
        if anchor.item.cell.y0 <= limit and _in_column(headings, anchor, cell)
    ]
    if not above:
        return None
    return max(above, key=lambda anchor: anchor.item.cell.y0).role


def role_of_label(label: str) -> str | None:
    """The role a name label names by its words ("Tên đơn vị mua hàng" gives the buyer)."""
    folded = fold(label)
    if any(contains_words(folded, word) for word in lab.BUYER_WORDS):
        return BUYER
    if any(contains_words(folded, word) for word in lab.SELLER_WORDS):
        return SELLER
    return None


def role_anchors(page: PageLayout) -> list[Heading]:
    """The name labels above the table whose words name a role: they own what stands below them
    (a tax code below "Tên đơn vị mua hàng" is the buyer's)."""
    found = []
    for item in page.occurrences(lab.ORG_NAME_LABELS):
        role = role_of_label(item.label)
        if role is not None and page.in_heading(item.cell):
            found.append(Heading(role, item))
    return found


def person_anchors(page: PageLayout) -> list[Heading]:
    """The buyer's person label above the table with nothing beside it ("Họ tên người mua hàng"):
    it owns the name and the tax code of the block below it, as a heading does."""
    found = []
    for item in page.occurrences(lab.PERSON_LABELS):
        if item.value is None and page.in_heading(item.cell):
            found.append(Heading(BUYER, item))
    return found


def owned_labels(
    page: PageLayout,
    anchors: list[Heading],
    labels: tuple[str, ...],
    *,
    by_words: bool,
    headings: list[Heading] | None = None,
) -> list[Owned]:
    """The labels of ``labels`` that have a value above the table, with their roles: the heading
    above them, else (``by_words``) the role their words name."""
    out: list[Owned] = []
    for item in page.occurrences(labels):
        if item.value is None or not page.in_heading(item.cell):
            continue
        role = role_of_label(item.label) if by_words else None
        if role is None:
            role = owner_of(anchors, anchors if headings is None else headings, item.cell)
        out.append(Owned(role, item))
    return out
