"""Held-out invoice families of M15-T31: measured only, never read by rule code.

Eight families (six invoice layouts and two look-alikes). The layouts are in the modules
``invoice_held_out_2`` to ``invoice_held_out_4``. They come last in ``ALL_INVOICE_FAMILIES``, so
no other family's bytes depend on them. Rule code never names this module (guard test
``test_held_out_guard``).
"""

from __future__ import annotations

from typing import Final

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_content import InvoiceFamily, Layout
from docsearch_testkit.invoice_held_out_2 import draw_01, draw_02
from docsearch_testkit.invoice_held_out_3 import draw_04, draw_05, draw_06, draw_07, draw_08
from docsearch_testkit.invoice_held_out_4 import draw_03


def _family(name: str, layout: Layout, doc_type: DocumentType | None) -> InvoiceFamily:
    return InvoiceFamily(
        name=name, split=Split.HELD_OUT, doc_type=doc_type, tags=frozenset(), layout=layout
    )


HELD_OUT_INVOICES: Final[tuple[InvoiceFamily, ...]] = (
    _family("fresh_01", draw_01, DocumentType.INVOICE),
    _family("fresh_02", draw_02, DocumentType.INVOICE),
    _family("fresh_03", draw_03, DocumentType.INVOICE),
    _family("fresh_04", draw_04, DocumentType.INVOICE),
    _family("fresh_05", draw_05, DocumentType.INVOICE),
    _family("fresh_06", draw_06, DocumentType.INVOICE),
    _family("fresh_07", draw_07, None),
    _family("fresh_08", draw_08, None),
)
