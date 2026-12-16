"""The good, broken and bulk invoices of the synthetic e-invoice set (M13-T02).

Each builder draws from the seeded generator in a fixed order, so the same seed gives the same
invoices. A good invoice breaks no rule (``flags`` is empty). A broken invoice is a good one
with one value changed afterwards: its ``flags`` name exactly the rule that must fail.
"""

from __future__ import annotations

import base64
import random
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party
from docsearch_testkit.einvoice_build import (
    ADDRESSES,
    ITEMS,
    NUMERIC_RATES,
    PERSON_NAMES,
    SELLER_NAMES,
    Head,
    amount_words,
    assemble,
    authority_code,
    discount_line,
    line,
    personal_id,
    random_buyer,
    random_day,
    random_party,
    random_serial,
)
from docsearch_testkit.einvoice_xml import XmlLayout

SIGNATURE_BYTES: int = 64
_MINUTES: int = 60
_STEP_TO_BROKEN: Decimal = Decimal(1000)


@dataclass(frozen=True, slots=True)
class Case:
    """One planned XML file: its invoice, its layout and the rules that must fail."""

    group: str
    name: str
    invoice: EInvoice
    layout: XmlLayout
    flags: tuple[str, ...] = ()


def head_of(inv: EInvoice) -> Head:
    """The header values of an invoice, to rebuild it with ``assemble``."""
    return Head(
        form=inv.form,
        serial=inv.serial,
        number=inv.number,
        issue_date=inv.issue_date,
        signing_date=inv.signing_date,
        currency=inv.currency,
        exchange_rate=inv.exchange_rate,
        tax_authority_code=inv.tax_authority_code or "",
        signature_present=inv.signature_present,
        kind=inv.kind,
        related_invoice=inv.related_invoice,
    )


def _layout(rng: random.Random, **changes: bool) -> XmlLayout:
    """Random signing time and signature value; ``changes`` set the envelope or namespace."""
    clock = f"{rng.randrange(24):02d}:{rng.randrange(_MINUTES):02d}:00"
    signature = base64.b64encode(rng.randbytes(SIGNATURE_BYTES)).decode("ascii")
    return XmlLayout(
        envelope=changes.get("envelope", False),
        namespace=changes.get("namespace", False),
        signing_time=clock,
        signature_value=signature,
    )


def _goods(rng: random.Random, rates: tuple[str, ...], currency: str) -> list[InvoiceLine]:
    """One goods line per rate. VND: whole amounts; other currencies: 3-decimal quantities."""
    lines: list[InvoiceLine] = []
    for number, rate in enumerate(rates, start=1):
        item = rng.choice(ITEMS)
        if currency == "VND":
            qty = Decimal(rng.randint(1, 50))
            price = Decimal(rng.randrange(10_000, 2_000_000, 1_000))
        else:
            qty = Decimal(rng.randint(1, 99_999)).scaleb(-3)
            price = Decimal(rng.randint(100, 99_999)).scaleb(-2)
        lines.append(line(number, item, qty=qty, price=price, rate=rate, currency=currency))
    return lines


def _issue_and_signing(rng: random.Random, *, signed: bool = True) -> tuple[date, date | None]:
    issue = random_day(rng)
    signing = issue + timedelta(days=rng.randrange(2)) if signed else None
    return issue, signing


def _head(
    rng: random.Random,
    issue: date,
    signing: date | None,
    *,
    currency: str = "VND",
    exchange: Decimal | None = None,
    kind: InvoiceKind = InvoiceKind.ORIGINAL,
) -> Head:
    related = None
    if kind is not InvoiceKind.ORIGINAL:
        related = f"1|{random_serial(rng, issue)}|{rng.randrange(1, 10**7):08d}"
    return Head(
        form="1",
        serial=random_serial(rng, issue),
        number=f"{rng.randrange(1, 10**8):08d}",
        issue_date=issue,
        signing_date=signing,
        currency=currency,
        exchange_rate=exchange,
        tax_authority_code=authority_code(rng),
        signature_present=signing is not None,
        kind=kind,
        related_invoice=related,
    )


def _standard(
    rng: random.Random,
    rates: tuple[str, ...],
    *,
    currency: str = "VND",
    exchange: Decimal | None = None,
    kind: InvoiceKind = InvoiceKind.ORIGINAL,
    buyer: Party | None = None,
    seller: Party | None = None,
    signed: bool = True,
) -> EInvoice:
    issue, signing = _issue_and_signing(rng, signed=signed)
    head = _head(rng, issue, signing, currency=currency, exchange=exchange, kind=kind)
    seller_party = seller or random_party(rng, SELLER_NAMES)
    buyer_party = buyer or random_buyer(rng)
    return assemble(seller_party, buyer_party, _goods(rng, rates, currency), head)


def good_cases(rng: random.Random) -> list[Case]:
    """The twelve named good invoices, in a fixed order."""
    single = ("10%", "10%", "10%")
    usd_rates = ("10%", "0%")
    named: list[tuple[str, EInvoice, XmlLayout]] = []
    named.append(("single_rate", _standard(rng, single), _layout(rng)))
    named.append(("multi_rate", _standard(rng, ("0%", "5%", "8%", "10%", "10%")), _layout(rng)))
    named.append(("kct_kkknt", _standard(rng, ("KCT", "KKKNT", "10%")), _layout(rng)))
    discounted = _standard(rng, ("10%", "10%"))
    discount = discount_line(3, Decimal(200_000), "10%")
    named.append(("discount", _with_discount(discounted, discount), _layout(rng)))
    usd = _standard(rng, usd_rates, currency="USD", exchange=Decimal(25_000))
    named.append(("usd", usd, _layout(rng)))
    adjust = _standard(rng, single, kind=InvoiceKind.ADJUSTMENT)
    named.append(("adjustment", adjust, _layout(rng)))
    replace_inv = _standard(rng, single, kind=InvoiceKind.REPLACEMENT)
    named.append(("replacement", replace_inv, _layout(rng)))
    personal = _standard(rng, single, buyer=_personal_buyer(rng))
    named.append(("personal_buyer", personal, _layout(rng)))
    named.append(("envelope", _standard(rng, single), _layout(rng, envelope=True)))
    named.append(("namespace", _standard(rng, single), _layout(rng, namespace=True)))
    unsigned = _standard(rng, single, signed=False)
    named.append(("unsigned", unsigned, _layout(rng)))
    branch_seller = random_party(rng, SELLER_NAMES, branch=True)
    named.append(("branch_seller", _standard(rng, single, seller=branch_seller), _layout(rng)))
    return [
        Case("good", f"good_{number:02d}_{name}", inv, layout)
        for number, (name, inv, layout) in enumerate(named, start=1)
    ]


def _with_discount(inv: EInvoice, discount: InvoiceLine) -> EInvoice:
    """Add a discount line and recompute the totals from the lines."""
    return assemble(inv.seller, inv.buyer, [*inv.lines, discount], head_of(inv))


def _personal_buyer(rng: random.Random) -> Party:
    return Party(
        name=rng.choice(PERSON_NAMES), tax_code=personal_id(rng), address=rng.choice(ADDRESSES)
    )


def _with_total_words(inv: EInvoice, total: Decimal) -> EInvoice:
    return replace(inv, total=total, total_in_words=amount_words(total, inv.currency))


def broken_cases(rng: random.Random) -> list[Case]:
    """Ten broken invoices, one rule each: the flags name that rule."""
    base = _standard(rng, ("10%", "10%", "10%"))
    usd_base = _standard(rng, ("10%", "0%"), currency="USD", exchange=Decimal(25_000))
    code = base.seller.tax_code or ""
    wrong_digit = (int(code[9]) + 1) % 10
    wrong_seller = replace(base.seller, tax_code=code[:9] + str(wrong_digit))
    first = replace(base.lines[0], amount=(base.lines[0].amount or Decimal(0)) + _STEP_TO_BROKEN)
    line_amount = assemble(base.seller, base.buyer, [first, *base.lines[1:]], head_of(base))
    summary = base.rate_summaries[0]
    bumped = replace(summary, taxable_amount=summary.taxable_amount + _STEP_TO_BROKEN)
    rate_sum = replace(base, rate_summaries=(bumped, *base.rate_summaries[1:]))
    seven = [replace(item, vat_rate="7%") for item in base.lines]
    vat_rate = assemble(base.seller, base.buyer, seven, head_of(base))
    cases = [
        ("tax_code", replace(base, seller=wrong_seller), ("tax_code",)),
        ("line_amount", line_amount, ("line_amount",)),
        ("rate_sum", rate_sum, ("rate_sum",)),
        ("total", _with_total_words(base, base.total + _STEP_TO_BROKEN), ("total",)),
        ("vat_rate", vat_rate, ("vat_rate",)),
        ("date_future", _redate(base, date(2099, 1, 1), date(2099, 1, 1)), ("date",)),
        ("date_old", _redate(base, date(2017, 6, 30), date(2017, 6, 30)), ("date",)),
        ("date_signing", _redate(base, date(2024, 5, 10), date(2024, 5, 9)), ("date",)),
        ("words", _wrong_words(base), ("words",)),
        ("currency", replace(usd_base, exchange_rate=None), ("currency",)),
    ]
    return [
        Case("broken", f"broken_{number:02d}_{name}", inv, _layout(rng), flags)
        for number, (name, inv, flags) in enumerate(cases, start=1)
    ]


def _redate(inv: EInvoice, issue: date, signing: date) -> EInvoice:
    return replace(inv, issue_date=issue, signing_date=signing)


def _wrong_words(inv: EInvoice) -> EInvoice:
    """The words spell the total plus 1000; the total itself stays right."""
    wrong = amount_words(inv.total + _STEP_TO_BROKEN, inv.currency)
    return replace(inv, total_in_words=wrong)


def bulk_cases(rng: random.Random, count: int) -> list[Case]:
    """``count`` good invoices with 1 to 8 lines and rates from the four numeric rates."""
    cases: list[Case] = []
    for number in range(1, count + 1):
        rates = tuple(rng.choice(NUMERIC_RATES) for _ in range(rng.randint(1, 8)))
        inv = _standard(rng, rates)
        cases.append(Case("bulk", f"bulk_{number:05d}", inv, _layout(rng)))
    return cases
