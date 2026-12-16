"""Truth sidecars of the synthetic e-invoices (M13-T02).

Each file gets ``<name>.xml.truth.json`` next to it: the expected outcome, the expected check
flags, the invoice as ``EInvoice`` JSON (or null for a bad file) and the PDF name. Decimals are
written as strings (no float), dates as ISO text, keys sorted, UTF-8, ``\\n`` line ends. Pure
functions except the two file helpers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary


@dataclass(frozen=True, slots=True)
class TruthEntry:
    """The truth of one generated file.

    Attributes:
        file: File name of the XML, e.g. "good_01.xml".
        expected: "invoice", "xml_unsafe", "einvoice_invalid" or "not_invoice".
        expected_flags: Check codes that must fail (exactly one for a broken invoice).
        invoice: The invoice as written, or None for a bad file.
        pdf: File name of the PDF, or None.
    """

    file: str
    expected: str
    expected_flags: tuple[str, ...]
    invoice: EInvoice | None
    pdf: str | None


def _dec(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def _dec_in(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _date(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _date_in(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


def _party_json(party: Party) -> dict[str, Any]:
    return {
        "name": party.name,
        "tax_code": party.tax_code,
        "address": party.address,
        "buyer_name": party.buyer_name,
    }


def _party_in(data: dict[str, Any]) -> Party:
    return Party(
        name=data["name"],
        tax_code=data["tax_code"],
        address=data["address"],
        buyer_name=data["buyer_name"],
    )


def _line_json(item: InvoiceLine) -> dict[str, Any]:
    return {
        "number": item.number,
        "name": item.name,
        "unit": item.unit,
        "quantity": _dec(item.quantity),
        "unit_price": _dec(item.unit_price),
        "discount": _dec(item.discount),
        "amount": _dec(item.amount),
        "vat_rate": item.vat_rate,
        "is_discount_line": item.is_discount_line,
    }


def _line_in(data: dict[str, Any]) -> InvoiceLine:
    return InvoiceLine(
        number=data["number"],
        name=data["name"],
        unit=data["unit"],
        quantity=_dec_in(data["quantity"]),
        unit_price=_dec_in(data["unit_price"]),
        discount=_dec_in(data["discount"]),
        amount=_dec_in(data["amount"]),
        vat_rate=data["vat_rate"],
        is_discount_line=data["is_discount_line"],
    )


def _rate_json(item: RateSummary) -> dict[str, Any]:
    return {
        "vat_rate": item.vat_rate,
        "taxable_amount": _dec(item.taxable_amount),
        "vat_amount": _dec(item.vat_amount),
    }


def _rate_in(data: dict[str, Any]) -> RateSummary:
    return RateSummary(
        vat_rate=data["vat_rate"],
        taxable_amount=Decimal(data["taxable_amount"]),
        vat_amount=_dec_in(data["vat_amount"]),
    )


def invoice_to_json(inv: EInvoice) -> dict[str, Any]:
    """The invoice as a JSON-ready dict: every field, Decimals as strings, dates ISO."""
    return {
        "form": inv.form,
        "serial": inv.serial,
        "number": inv.number,
        "issue_date": _date(inv.issue_date),
        "currency": inv.currency,
        "seller": _party_json(inv.seller),
        "buyer": _party_json(inv.buyer),
        "lines": [_line_json(item) for item in inv.lines],
        "rate_summaries": [_rate_json(item) for item in inv.rate_summaries],
        "subtotal": _dec(inv.subtotal),
        "vat_total": _dec(inv.vat_total),
        "discount_total": _dec(inv.discount_total),
        "total": _dec(inv.total),
        "total_in_words": inv.total_in_words,
        "exchange_rate": _dec(inv.exchange_rate),
        "signing_date": _date(inv.signing_date),
        "tax_authority_code": inv.tax_authority_code,
        "signature_present": inv.signature_present,
        "kind": inv.kind.value,
        "related_invoice": inv.related_invoice,
    }


def invoice_from_json(data: dict[str, Any]) -> EInvoice:
    """The inverse of ``invoice_to_json``: ``invoice_from_json(invoice_to_json(x)) == x``."""
    return EInvoice(
        form=data["form"],
        serial=data["serial"],
        number=data["number"],
        issue_date=date.fromisoformat(data["issue_date"]),
        currency=data["currency"],
        seller=_party_in(data["seller"]),
        buyer=_party_in(data["buyer"]),
        lines=tuple(_line_in(item) for item in data["lines"]),
        rate_summaries=tuple(_rate_in(item) for item in data["rate_summaries"]),
        subtotal=_dec_in(data["subtotal"]),
        vat_total=_dec_in(data["vat_total"]),
        discount_total=_dec_in(data["discount_total"]),
        total=Decimal(data["total"]),
        total_in_words=data["total_in_words"],
        exchange_rate=_dec_in(data["exchange_rate"]),
        signing_date=_date_in(data["signing_date"]),
        tax_authority_code=data["tax_authority_code"],
        signature_present=data["signature_present"],
        kind=InvoiceKind(data["kind"]),
        related_invoice=data["related_invoice"],
    )


def truth_to_json(entry: TruthEntry) -> str:
    """The sidecar text: sorted keys, two-space indent, one trailing newline."""
    data = {
        "file": entry.file,
        "expected": entry.expected,
        "expected_flags": list(entry.expected_flags),
        "invoice": None if entry.invoice is None else invoice_to_json(entry.invoice),
        "pdf": entry.pdf,
    }
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def write_truth(folder: Path, entry: TruthEntry) -> Path:
    """Write the sidecar next to the XML file and return its path."""
    target = folder / f"{entry.file}.truth.json"
    target.write_bytes(truth_to_json(entry).encode("utf-8"))
    return target


def read_truth(path: Path) -> TruthEntry:
    """Read a sidecar written by ``write_truth``."""
    data = json.loads(path.read_bytes().decode("utf-8"))
    invoice = None if data["invoice"] is None else invoice_from_json(data["invoice"])
    return TruthEntry(
        file=data["file"],
        expected=data["expected"],
        expected_flags=tuple(data["expected_flags"]),
        invoice=invoice,
        pdf=data["pdf"],
    )
