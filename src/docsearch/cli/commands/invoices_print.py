"""Text and JSON shapes of the ``invoices`` commands (M13-T09).

Amounts are strings in JSON: they are exact decimals, and a JSON number would be read as a float
by many tools and lose cents. Text output uses the Vietnamese separators: ``.`` for thousands and
``,`` before the decimals; VND has no decimals. Nothing here reads the index; the commands pass the
service results in. The JSON keys are documented in ``docs/cli-json.md`` and tested against it.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import typer

from docsearch.cli.output import JSON_SCHEMA_VERSION, print_table
from docsearch.domain.invoice import CurrencyTotals, EInvoice, InvoiceLine, InvoiceSummary
from docsearch.domain.invoice_query import InvoiceDetail, InvoicePage, InvoiceQuery

LIST_HEADERS: tuple[str, ...] = (
    "ID",
    "Date",
    "Form/Serial/Number",
    "Seller",
    "Total",
    "Cur",
    "Flags",
)
NO_FLAGS = "-"
ZERO_DIGITS_CURRENCY = "VND"


def amount_text(value: Decimal | None) -> str | None:
    """The exact decimal as plain text (never an exponent); None stays None."""
    return None if value is None else f"{value:f}"


def format_amount(value: Decimal, currency: str) -> str:
    """Text for people: thousands with ``.``, decimals with ``,``; VND has none."""
    digits = 0 if currency == ZERO_DIGITS_CURRENCY else 2
    rounded = value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    whole, _, fraction = f"{abs(rounded):f}".partition(".")
    text = f"{int(whole):,}".replace(",", ".")
    if digits:
        text += f",{fraction}"
    return f"-{text}" if rounded < 0 else text


def totals_line(totals: CurrencyTotals) -> str:
    """One line per currency: count, subtotal, VAT and total."""
    cur = totals.currency
    return (
        f"{cur}: count {totals.count} · subtotal {format_amount(totals.subtotal, cur)}"
        f" · VAT {format_amount(totals.vat_total, cur)}"
        f" · total {format_amount(totals.total, cur)}"
    )


def _list_cells(item: InvoiceSummary) -> list[object]:
    return [
        item.id,
        item.issue_date.isoformat(),
        f"{item.form}/{item.serial}/{item.number}",
        item.seller_name,
        format_amount(item.total, item.currency),
        item.currency,
        ", ".join(item.flag_codes) or NO_FLAGS,
    ]


def print_list_text(page: InvoicePage, totals: tuple[CurrencyTotals, ...]) -> None:
    """The table of one page, the range it shows and the totals per currency."""
    if page.total == 0:
        typer.echo("No invoices match the filters.")
        return
    if not page.items:
        typer.echo(f"No invoices on this page; {page.total} match.")
    else:
        print_table(LIST_HEADERS, [_list_cells(item) for item in page.items])
        first, last = page.offset + 1, page.offset + len(page.items)
        typer.echo(f"Showing {first}\u2013{last} of {page.total} invoices.")
    for line in totals:
        typer.echo(totals_line(line))


def query_dict(query: InvoiceQuery, sort_name: str) -> dict[str, Any]:
    """The filters of a list as JSON: dates as ``YYYY-MM-DD``, amounts as strings."""
    return {
        "seller": query.seller,
        "buyer": query.buyer,
        "tax_code": query.tax_code,
        "total_min": amount_text(query.total_min),
        "total_max": amount_text(query.total_max),
        "period": None if query.period is None else query.period.value,
        "date_from": None if query.date_from is None else query.date_from.isoformat(),
        "date_to": None if query.date_to is None else query.date_to.isoformat(),
        "flagged_only": query.flagged_only,
        "currency": query.currency,
        "sort": sort_name,
        "limit": query.limit,
        "offset": query.offset,
    }


def invoice_row(detail: InvoiceDetail) -> dict[str, Any]:
    """The Invoice row of one invoice: the keys of a list entry."""
    stored = detail.stored
    inv = stored.invoice
    pdf = None if detail.pdf_path is None else str(detail.pdf_path)
    return {
        "id": stored.id,
        "file": str(detail.xml_path),
        "form": inv.form,
        "serial": inv.serial,
        "number": inv.number,
        "issue_date": inv.issue_date.isoformat(),
        "seller": inv.seller.name,
        "seller_tax_code": inv.seller.tax_code,
        "buyer": inv.buyer.name,
        "buyer_tax_code": inv.buyer.tax_code,
        "currency": inv.currency,
        "subtotal": amount_text(inv.subtotal),
        "vat": amount_text(inv.vat_total),
        "total": f"{inv.total:f}",
        "flags": [flag.code for flag in stored.flags],
        "pdf": pdf,
    }


def totals_dict(totals: CurrencyTotals) -> dict[str, Any]:
    """The Invoice totals of one currency."""
    return {
        "currency": totals.currency,
        "count": totals.count,
        "subtotal": f"{totals.subtotal:f}",
        "vat": f"{totals.vat_total:f}",
        "total": f"{totals.total:f}",
    }


def list_dict(
    query: InvoiceQuery,
    sort_name: str,
    page: InvoicePage,
    rows: list[dict[str, Any]],
    totals: tuple[CurrencyTotals, ...],
) -> dict[str, Any]:
    """The whole JSON of ``invoices list``."""
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "query": query_dict(query, sort_name),
        "total": page.total,
        "offset": page.offset,
        "invoices": rows,
        "totals": [totals_dict(line) for line in totals],
    }


def _line_dict(line: InvoiceLine) -> dict[str, Any]:
    return {
        "number": line.number,
        "name": line.name,
        "unit": line.unit,
        "quantity": amount_text(line.quantity),
        "unit_price": amount_text(line.unit_price),
        "discount": amount_text(line.discount),
        "amount": amount_text(line.amount),
        "vat_rate": line.vat_rate,
        "discount_line": line.is_discount_line,
    }


def detail_dict(detail: InvoiceDetail) -> dict[str, Any]:
    """The Invoice detail of one invoice: the row keys and the parts of the invoice."""
    stored = detail.stored
    inv = stored.invoice
    data = invoice_row(detail)
    data.update(
        {
            "exchange_rate": amount_text(inv.exchange_rate),
            "discount": amount_text(inv.discount_total),
            "total_in_words": inv.total_in_words,
            "signing_date": None if inv.signing_date is None else inv.signing_date.isoformat(),
            "kind": inv.kind.value,
            "related_invoice": inv.related_invoice,
            "signature_present": inv.signature_present,
            "tax_authority_code": inv.tax_authority_code,
            "pdf_link": stored.pdf_link,
            "lines": [_line_dict(line) for line in inv.lines],
            "rates": [
                {
                    "vat_rate": rate.vat_rate,
                    "taxable_amount": f"{rate.taxable_amount:f}",
                    "vat_amount": amount_text(rate.vat_amount),
                }
                for rate in inv.rate_summaries
            ],
            "flag_details": [
                {"code": flag.code, "values": dict(flag.values)} for flag in stored.flags
            ],
        }
    )
    return data


def print_detail_text(detail: InvoiceDetail) -> None:
    """The fields, parties, items, rate summaries, totals, flags and PDF of one invoice."""
    stored = detail.stored
    inv = stored.invoice
    cur = inv.currency
    typer.echo(f"Invoice {stored.id}: {inv.form}/{inv.serial}/{inv.number} ({inv.kind.value})")
    signed = "-" if inv.signing_date is None else inv.signing_date.isoformat()
    typer.echo(f"Issued: {inv.issue_date.isoformat()}   Signed: {signed}")
    if inv.related_invoice is not None:
        typer.echo(f"Related invoice: {inv.related_invoice}")
    for title, party in (("Seller", inv.seller), ("Buyer", inv.buyer)):
        typer.echo(f"{title}: {party.name}")
        typer.echo(f"  Tax code: {party.tax_code or '-'}")
        typer.echo(f"  Address: {party.address or '-'}")
    typer.echo(f"File: {detail.xml_path}")
    typer.echo("Items:")
    for line in inv.lines:
        typer.echo(_item_text(line))
    typer.echo("VAT rates:")
    for rate in inv.rate_summaries:
        vat = "-" if rate.vat_amount is None else format_amount(rate.vat_amount, cur)
        typer.echo(
            f"  {rate.vat_rate}: taxable {format_amount(rate.taxable_amount, cur)}, VAT {vat}"
        )
    _print_money(inv, cur)
    signature = "present (not verified)" if inv.signature_present else "none"
    typer.echo(f"Signature: {signature}   Tax authority code: {inv.tax_authority_code or '-'}")
    _print_flags(detail)
    pdf = "none" if detail.pdf_path is None else str(detail.pdf_path)
    typer.echo(f"PDF: {pdf} (link: {stored.pdf_link})")


def _item_text(line: InvoiceLine) -> str:
    number = "-" if line.number is None else str(line.number)
    qty = "-" if line.quantity is None else f"{line.quantity:f}"
    price = "-" if line.unit_price is None else f"{line.unit_price:f}"
    amount = "-" if line.amount is None else f"{line.amount:f}"
    return f"  {number}. {line.name}: {qty} x {price} = {amount} (VAT {line.vat_rate or '-'})"


def _print_money(inv: EInvoice, cur: str) -> None:
    subtotal = _money(inv.subtotal, cur)
    vat = _money(inv.vat_total, cur)
    discount = _money(inv.discount_total, cur)
    typer.echo(f"Subtotal: {subtotal}   VAT: {vat}   Discount: {discount}")
    typer.echo(f"Total: {format_amount(inv.total, cur)} {cur}")
    if inv.total_in_words:
        typer.echo(f"In words: {inv.total_in_words}")
    if inv.exchange_rate is not None:
        typer.echo(f"Exchange rate: {inv.exchange_rate:f}")


def _money(value: Decimal | None, cur: str) -> str:
    return "-" if value is None else format_amount(value, cur)


def _print_flags(detail: InvoiceDetail) -> None:
    if not detail.stored.flags:
        typer.echo("Flags: none")
        return
    typer.echo("Flags:")
    for flag in detail.stored.flags:
        values = ", ".join(f"{name} {value}" for name, value in flag.values)
        typer.echo(f"  {flag.code}: {values}" if values else f"  {flag.code}")


def export_dict(count: int, target: Path) -> dict[str, Any]:
    """The JSON of ``invoices export``."""
    return {"exported": count, "file": str(target)}


def print_export_text(count: int, target: Path) -> None:
    """One line: how many invoices were written and where."""
    typer.echo(f"Exported {count} invoices to {target}")
