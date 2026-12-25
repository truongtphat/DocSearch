"""The tax code of a party (M15-T30, split of parties.py): the code beside its label."""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.finders.base import DIGIT_REPAIRED, PERSONAL_ID, repair_digits
from docsearch.fields.invoices.context import PageLayout, Reading
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage
from docsearch.text.tax_code import TaxCodeForm, parse_tax_code

_CODE_SPLIT_RE: Final = re.compile(r"[:/]")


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


# An English form in brackets that stands on the line below its label ("Mã số thuế" over
# "(Tax code)"); the code is then in the cell beside it.
_BRACKETED_ENGLISH_RE: Final = re.compile(r"\([A-Za-z][A-Za-z .]*\)")


def _code_cells(page: PageLayout, item: LabelOnPage) -> list[LayoutCell]:
    """The cells that may hold the code of a tax label, in order: its value (and the cell beside
    a bracketed English form that is the value), then the label's own cell."""
    cells: list[LayoutCell] = []
    if item.value is not None:
        cells.append(item.value.cell)
        if _BRACKETED_ENGLISH_RE.fullmatch(item.value.cell.text.strip()):
            cells += page.right_cells(item.value.cell)[:1]
    cells.append(item.cell)
    return cells


def tax_of_label(page: PageLayout, field: str, item: LabelOnPage) -> Reading | None:
    """The code of a tax label: its value, else the label's own cell ("Mã số thuế / Tax code")."""
    for cell in _code_cells(page, item):
        found = _tax_from_cell(page, field, cell)
        if found is not None:
            return found
    return None
