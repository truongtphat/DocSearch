"""Sheet names, headers and column widths of the invoice export (M13-T08, M15-T14).

The headers are in English on purpose: this is a data file for spreadsheets. The sheet Invoices
keeps its M13 columns in place, adds the four source columns and then the File column (the path of
the row's own file). ``invoice_export``
imports these names, so they stay importable from there.
"""

from __future__ import annotations

INVOICE_SHEET = "Invoices"
LINE_SHEET = "Lines"
FLAG_SHEET = "Flags"
FIELD_SHEET = "Fields"
INVOICE_HEADERS: tuple[str, ...] = (
    "No.",
    "Form",
    "Serial",
    "Number",
    "Issue date",
    "Seller",
    "Seller tax code",
    "Buyer",
    "Buyer tax code",
    "Currency",
    "Exchange rate",
    "Subtotal",
    "VAT",
    "Discount",
    "Total",
    "Flags",
    "PDF",
    "XML file",
    "Source",
    "Settled",
    "To check",
    "Copies",
    "File",
)
INVOICE_WIDTHS: tuple[int, ...] = (
    8,
    8,
    12,
    12,
    14,
    40,
    16,
    40,
    16,
    10,
    14,
    16,
    14,
    14,
    16,
    30,
    10,
    70,
    10,
    10,
    10,
    10,
    70,
)
LINE_HEADERS: tuple[str, ...] = (
    "Invoice No.",
    "Line",
    "Item",
    "Unit",
    "Quantity",
    "Unit price",
    "Discount",
    "Amount",
    "VAT rate",
    "Discount line",
)
LINE_WIDTHS: tuple[int, ...] = (12, 8, 40, 10, 12, 14, 14, 16, 10, 14)
FLAG_HEADERS: tuple[str, ...] = ("Invoice No.", "Check", "Details")
FLAG_WIDTHS: tuple[int, ...] = (12, 24, 80)
FIELD_HEADERS: tuple[str, ...] = (
    "Invoice No.",
    "Field",
    "Index",
    "Value",
    "State",
    "Level",
    "Page",
    "As written",
)
FIELD_WIDTHS: tuple[int, ...] = (12, 24, 8, 40, 12, 10, 8, 80)
