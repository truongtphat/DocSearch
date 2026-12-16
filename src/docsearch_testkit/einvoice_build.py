"""Values of the synthetic e-invoices: parties, tax codes, lines and totals (M13-T02).

Everything is fictional. Tax codes are computed at run time from random prefixes with the
official check digit, so they are valid; they only ever go to the output folder. ``assemble``
computes the tax summary and the totals from the lines; the broken variants change one value
afterwards. Amounts are ``Decimal``; VAT is rounded half up to the currency's unit.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary
from docsearch.text.tax_code import check_digit
from docsearch_testkit.vi_number_speller import spell

NUMERIC_RATES: Final = ("0%", "5%", "8%", "10%")
EXEMPT_RATES: Final = ("KCT", "KKKNT")
SELLER_NAMES: Final = (
    "Công ty TNHH Sao Mai Hư Cấu",
    "Công ty CP Thương mại Biển Xanh Giả Định",
    "Công ty TNHH Tư vấn Hạt Giống Mẫu",
    "Công ty TNHH Vận tải Đồi Thông Thử Nghiệm",
)
BUYER_NAMES: Final = (
    "Công ty TNHH Dịch vụ Suối Bạc Mẫu",
    "Công ty CP Đầu tư Núi Trăng Giả Lập",
    "Công ty TNHH Sản xuất Gió Biếc Hư Cấu",
)
PERSON_NAMES: Final = ("Trần Thị Hư Cấu", "Lê Minh Thử Nghiệm", "Phạm Văn Giả Định")
ADDRESSES: Final = (
    "Số 12 Đường Hư Cấu, Quận Mẫu, TP Thử Nghiệm",
    "Số 5 Phố Giả Định, Huyện Mẫu, Tỉnh Thử Nghiệm",
    "Số 88 Đường Demo, Phường Giả Lập, TP Ví Dụ",
)
ITEMS: Final = (
    ("Dịch vụ tư vấn", "Giờ"),
    ("Hàng hóa mẫu A", "Cái"),
    ("Phần mềm thử nghiệm", "Bộ"),
    ("Văn phòng phẩm giả lập", "Gói"),
    ("Vận chuyển hư cấu", "Chuyến"),
    ("Hàng hóa mẫu B", "Kg"),
)
_LETTERS: Final = "ABCDEFGHKLMNPQRSTUVXY"
_CURRENCY_UNITS: Final = {"VND": Decimal("1")}
_CENT: Final = Decimal("0.01")
_FIRST_DAY: Final = date(2024, 1, 1)
_DAY_SPAN: Final = 730


@dataclass(frozen=True, slots=True)
class Head:
    """Header values that ``assemble`` does not compute."""

    form: str
    serial: str
    number: str
    issue_date: date
    signing_date: date | None
    currency: str
    exchange_rate: Decimal | None
    tax_authority_code: str
    signature_present: bool
    kind: InvoiceKind = InvoiceKind.ORIGINAL
    related_invoice: str | None = None


def unit_of(currency: str) -> Decimal:
    """The smallest amount of a currency: 1 dong, 0.01 dollar."""
    return _CURRENCY_UNITS.get(currency, _CENT)


def tax_code(rng: random.Random, branch: bool = False) -> str:
    """A company tax code with a correct check digit; ``branch`` adds "-001"."""
    while True:
        prefix = str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(8))
        digit = check_digit(prefix)
        if digit is not None:
            code = f"{prefix}{digit}"
            return f"{code}-001" if branch else code


def personal_id(rng: random.Random) -> str:
    """A 12-digit personal ID (no check digit exists)."""
    return "".join(str(rng.randint(0, 9)) for _ in range(12))


def party(name: str, code: str | None, address: str, buyer_name: str | None = None) -> Party:
    """A party as written in the invoice."""
    return Party(name=name, tax_code=code, address=address, buyer_name=buyer_name)


def random_party(rng: random.Random, names: tuple[str, ...], *, branch: bool = False) -> Party:
    """A company party with a valid tax code, a name and an address drawn from the lists."""
    return party(rng.choice(names), tax_code(rng, branch), rng.choice(ADDRESSES))


def random_buyer(rng: random.Random) -> Party:
    """A company buyer (about one in three names a contact person) or a personal buyer."""
    if rng.random() < 0.3:
        return party(rng.choice(PERSON_NAMES), personal_id(rng), rng.choice(ADDRESSES))
    contact = rng.choice(PERSON_NAMES) if rng.random() < 0.3 else None
    return party(rng.choice(BUYER_NAMES), tax_code(rng), rng.choice(ADDRESSES), contact)


def quantize_amount(value: Decimal, currency: str) -> Decimal:
    """Round to the currency's unit, half up."""
    return value.quantize(unit_of(currency), rounding=ROUND_HALF_UP)


def plain_rate(rate: str) -> Decimal:
    """The number of a numeric rate: "10%" -> Decimal("10")."""
    return Decimal(rate[:-1])


def line(
    number: int,
    item: tuple[str, str],
    *,
    qty: Decimal,
    price: Decimal,
    rate: str,
    currency: str,
) -> InvoiceLine:
    """A goods line; the amount is quantity times unit price, rounded to the currency unit."""
    amount = quantize_amount(qty * price, currency)
    return InvoiceLine(number, item[0], item[1], qty, price, None, amount, rate)


def discount_line(number: int, amount: Decimal, rate: str) -> InvoiceLine:
    """A commercial discount line (TChat = 3): the amount is written positive."""
    return InvoiceLine(number, "Chiết khấu thương mại", None, None, None, None, amount, rate, True)


def _summary(
    rate: str, goods: list[InvoiceLine], discounts: list[InvoiceLine], currency: str
) -> RateSummary:
    """One rate row: the goods of the rate less its discount lines, then VAT on that net base."""
    base = sum((item.amount or Decimal(0) for item in goods), Decimal(0))
    base -= sum((item.amount or Decimal(0) for item in discounts), Decimal(0))
    if rate in EXEMPT_RATES:
        return RateSummary(rate, base, None)
    vat = quantize_amount(base * plain_rate(rate) / Decimal(100), currency)
    return RateSummary(rate, base, vat)


def assemble(seller: Party, buyer: Party, lines: list[InvoiceLine], head: Head) -> EInvoice:
    """Build the invoice (Vietnamese practice): a discount line (TChat = 3) reduces the taxable
    base of its VAT rate before VAT. Total = subtotal + VAT; the discount is not subtracted again.
    """
    rates = list(dict.fromkeys(item.vat_rate or "" for item in lines))
    summaries = tuple(
        _summary(
            rate,
            [item for item in lines if item.vat_rate == rate and not item.is_discount_line],
            [item for item in lines if item.vat_rate == rate and item.is_discount_line],
            head.currency,
        )
        for rate in rates
    )
    subtotal = sum((item.taxable_amount for item in summaries), Decimal(0))
    vat_total = sum((item.vat_amount or Decimal(0) for item in summaries), Decimal(0))
    discounts = [item.amount or Decimal(0) for item in lines if item.is_discount_line]
    discount_total = sum(discounts, Decimal(0)) if discounts else None
    total = subtotal + vat_total
    return EInvoice(
        form=head.form,
        serial=head.serial,
        number=head.number,
        issue_date=head.issue_date,
        currency=head.currency,
        seller=seller,
        buyer=buyer,
        lines=tuple(lines),
        rate_summaries=summaries,
        subtotal=subtotal,
        vat_total=vat_total,
        discount_total=discount_total,
        total=total,
        total_in_words=amount_words(total, head.currency),
        exchange_rate=head.exchange_rate,
        signing_date=head.signing_date,
        tax_authority_code=head.tax_authority_code,
        signature_present=head.signature_present,
        kind=head.kind,
        related_invoice=head.related_invoice,
    )


def amount_words(total: Decimal, currency: str) -> str:
    """The amount in words: "<words> đồng chẵn" for VND; "<words> đô la Mỹ" plus " <cents> xu"
    when the cents are not zero, for USD. Lowercase, as ``spell`` writes it."""
    if currency == "VND":
        return f"{spell(int(total))} đồng chẵn"
    dollars, cents = divmod(int(total * 100), 100)
    text = f"{spell(dollars)} đô la Mỹ"
    return f"{text} {spell(cents)} xu" if cents else text


def random_day(rng: random.Random) -> date:
    """A day in 2024 or 2025, drawn from the seed."""
    return date.fromordinal(_FIRST_DAY.toordinal() + rng.randrange(_DAY_SPAN))


def random_serial(rng: random.Random, issue: date) -> str:
    """A serial of the form C<YY>T<two letters>, e.g. "C24TAB"."""
    return f"C{issue.year % 100:02d}T" + "".join(rng.choice(_LETTERS) for _ in range(2))


def authority_code(rng: random.Random) -> str:
    """The tax authority code: "00" and 32 upper-case hex digits."""
    return "00" + "".join(rng.choice("0123456789ABCDEF") for _ in range(32))
