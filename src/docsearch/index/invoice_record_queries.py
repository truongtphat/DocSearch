"""SQL of one PDF or scan record of the invoice list, its XML cover and a page's paths (M15-T14).

``record_row_query`` reads the list columns of one record (the columns of ``page_query``), without
the hiding rule: a hidden record stays readable, and the service says which XML invoice hides it.
``cover_query`` finds that XML invoice; it applies the rules of ``HIDDEN`` the other way round
(D-119). ``file_paths_query`` reads the paths of several files in one statement. Values travel as
parameters only. Nothing here logs.
"""

from __future__ import annotations

from docsearch.index.invoice_list_queries import DISPLAY_COLUMNS, PDF_SOURCE_RANK

_RECORD_FROM = (
    f"(SELECT {PDF_SOURCE_RANK} AS src, r.id AS rid, NULL AS k "
    "FROM document_records r WHERE r.id = ?) p"
)

# The XML invoice ``h`` that covers the PDF record ``r``: linked to it, or the same invoice by
# serial, number and seller tax code (or total and date when a code is missing or unsettled), or
# linked to a PDF with the same content. The first one in id order is the cover.
COVER_QUERY = (
    "SELECT h.id FROM document_records r "
    "JOIN invoice_records s ON s.record_id = r.id "
    "JOIN invoices h ON (h.pdf_file_id = r.file_id "
    "OR (h.serial_key = s.serial_key AND h.number_key = s.number_key "
    "AND (h.seller_tax_key = s.seller_tax_key "
    "OR ((s.seller_tax_key IS NULL OR s.seller_tax_settled = 0 OR h.seller_tax_key IS NULL) "
    "AND h.total_minor = r.value_minor AND h.issue_date = r.main_date)))"
    " OR h.pdf_file_id IN (SELECT f.id FROM files f WHERE f.hash = r.content_hash)) "
    "WHERE r.id = ? ORDER BY h.id LIMIT 1"
)


# The XML invoice that covers a file (M15-T14, item 1 of the fix round): linked to the file, or
# linked to a file with the same content (D-119 rule c). Used when the file has no PDF record.
# Parameters: the file id, twice.
COVER_OF_FILE_QUERY = (
    "SELECT h.id FROM invoices h WHERE h.pdf_file_id = ? "
    "OR h.pdf_file_id IN (SELECT g.id FROM files g "
    "WHERE g.hash = (SELECT f.hash FROM files f WHERE f.id = ?)) "
    "ORDER BY h.id LIMIT 1"
)


def record_row_query() -> str:
    """One statement; its parameter is the record id. No row when the record does not exist."""
    return (
        f"SELECT {DISPLAY_COLUMNS} FROM {_RECORD_FROM} "
        "LEFT JOIN invoices i ON p.src = 0 AND i.id = p.rid "
        "LEFT JOIN document_records r ON p.src > 0 AND r.id = p.rid "
        "LEFT JOIN invoice_records s ON s.record_id = r.id"
    )


def file_paths_query(count: int) -> str:
    """``SELECT id, path`` of ``count`` files, the parameters being their ids."""
    marks = ", ".join("?" for _ in range(count))
    return f"SELECT id, path FROM files WHERE id IN ({marks})"
