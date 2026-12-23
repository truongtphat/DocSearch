"""The owner's field check sheet (M15-T03): the public names.

``write_sheet`` makes the ``.xlsx`` the owner fills in (never over an existing file);
``read_sheet`` turns the checked rows into expected documents for ``evaluate``. The work is in
``field_sheet_write`` and ``field_sheet_read``; the shared rules are in ``field_sheet_model``.
"""

from __future__ import annotations

from docsearch.accuracy.field_sheet_model import FieldSheetError, SheetDocument
from docsearch.accuracy.field_sheet_read import read_sheet
from docsearch.accuracy.field_sheet_write import write_sheet

__all__ = ["FieldSheetError", "SheetDocument", "read_sheet", "write_sheet"]
