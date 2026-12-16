"""Rule ``tax_code``: the seller's tax code must parse and pass its check digit; the buyer's is
checked only when present. A personal 12-digit ID is accepted (it has no check digit).
"""

from __future__ import annotations

from collections.abc import Iterator

from docsearch.domain.invoice import EInvoice, InvoiceFlag
from docsearch.invoices.checks.base import CheckContext, flag
from docsearch.text.tax_code import parse_tax_code


def _is_bad(code: str) -> bool:
    parsed = parse_tax_code(code)
    return parsed is None or parsed.check_ok is False


class TaxCodeCheck:
    """Seller and buyer tax codes: form and check digit."""

    code = "tax_code"

    def check(self, invoice: EInvoice, ctx: CheckContext) -> Iterator[InvoiceFlag]:
        seller_code = invoice.seller.tax_code
        if seller_code is None or _is_bad(seller_code):
            yield flag(self.code, ("party", "seller"))
        buyer_code = invoice.buyer.tax_code
        if buyer_code is not None and _is_bad(buyer_code):
            yield flag(self.code, ("party", "buyer"))
