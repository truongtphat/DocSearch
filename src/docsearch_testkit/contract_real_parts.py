"""Shared blocks of the realistic tuning contracts (M15-T46).

Each block writes its paragraph and its truth together through ``DraftBuilder``, so a passage
that is not in its paragraph is refused. A party comes in the heading styles and name places of
real papers. Truth rules: the role is the descriptive role without the party letter (the letter
only when nothing else is printed); payment terms are the payment sentence without its label;
names and tax codes carry no label. Names, addresses and codes are fictional.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Final, Literal

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    DraftBuilder,
    date_field,
    random_vnd,
    split_in_two,
    text_field,
    value_field,
    vnd_text,
    words_vnd,
    written_date,
)
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    END_DATE,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
)

PLACE: Final = "Thành phố Ví Dụ"
RIGHT_INDENT: Final = " " * 44

Heading = Literal[
    "bracket_letter",
    "bracket_role",
    "plain_letter",
    "plain_role",
    "clause",
    "letter_only",
]
NameAt = Literal["below", "split", "heading", "label"]
ClauseForm = Literal["hoac", "goi_tat"]


@dataclass(frozen=True, slots=True)
class Party:
    """A party as printed. ``role`` is the descriptive role without the letter.

    ``heading`` picks the heading style, ``name_at`` the place of the name. ``clause`` writes the
    party in one line with the role in ``(sau đây gọi là ...)``; ``clause_form`` picks how the
    letter is introduced there. ``authority`` is a whole line about the signer's authorisation;
    ``bank`` a whole account line (both invented). ``person`` marks a person who signs for
    himself or herself, with no seal.
    """

    letter: str
    role: str
    name: str
    tax: str | None
    address: str
    index: int
    heading: Heading = "bracket_letter"
    name_at: NameAt = "below"
    tax_label: str = "Mã số thuế"
    name_label: str = "Tên công ty"
    tax_first: bool = False
    representative: str | None = None
    position: str = "Giám đốc"
    authority: str | None = None
    bank: str | None = None
    clause_form: ClauseForm = "hoac"
    person: bool = False


def _prefix(party: Party) -> str:
    letter, role = party.letter, party.role
    if party.heading == "bracket_letter":
        return f"BÊN {letter} ({role})"
    if party.heading == "bracket_role":
        return f"{role} (Bên {letter})"
    if party.heading == "plain_letter":
        return f"BÊN {letter} - {role}"
    if party.heading == "plain_role":
        return f"{role} - Bên {letter}"
    return f"Bên {letter}"


def _heading_block(b: DraftBuilder, party: Party) -> None:
    """The heading paragraph and the name, in the place the party's ``name_at`` says."""
    role = f"Bên {party.letter}" if party.heading == "letter_only" else party.role
    role_field = text_field(PARTY_ROLE, role, party.index)
    name = split_in_two(party.name) if party.name_at == "split" else party.name
    name_field = text_field(PARTY_NAME, name, party.index)
    if party.name_at == "heading":
        b.line(f"{_prefix(party)}: {name}", role_field, name_field)
        return
    b.line(f"{_prefix(party)}:", role_field)
    if party.name_at == "label":
        b.line(f"{party.name_label}: {name}", name_field)
    else:
        b.line(name, name_field)


def _tax_line(b: DraftBuilder, party: Party) -> None:
    if party.tax is not None:
        text = f"{party.tax_label}: {party.tax}"
        b.line(text, text_field(PARTY_TAX_CODE, party.tax, party.index))


def _details(b: DraftBuilder, party: Party, *, with_address: bool = True) -> None:
    """Address, tax code and the optional authority, representative and bank lines."""
    address = f"Địa chỉ: {party.address}"
    if party.tax_first:
        _tax_line(b, party)
        if with_address:
            b.line(address)
    else:
        if with_address:
            b.line(address)
        _tax_line(b, party)
    if party.authority is not None:
        b.line(party.authority)
    if party.representative is not None:
        b.line(f"Đại diện: {party.representative}. Chức vụ: {party.position}.")
    if party.bank is not None:
        b.line(f"Số tài khoản: {party.bank}.")


def _clause_text(party: Party) -> str:
    """The one-line party: the name and address, then the role with the letter introduced."""
    if party.clause_form == "hoac":
        alias = f'hoặc "Bên {party.letter}"'
        return f'{party.name}, địa chỉ {party.address}, (sau đây gọi là "{party.role}" {alias}).'
    alias = f'gọi tắt là "Bên {party.letter}"'
    return f'{party.name}, địa chỉ {party.address}, (sau đây gọi là "{party.role}", {alias}).'


def add_party(b: DraftBuilder, party: Party) -> None:
    """Write one party: heading and name (or one clause), then its detail lines."""
    if party.heading == "clause":
        text = _clause_text(party)
        b.line(
            text,
            text_field(PARTY_NAME, party.name, party.index),
            text_field(PARTY_ROLE, party.role, party.index),
        )
        _details(b, party, with_address=False)
        return
    _heading_block(b, party)
    _details(b, party)


def other_company(rng: random.Random, taken: str) -> str:
    """A fictional company name that differs from ``taken``, ignoring case."""
    name = corpus.company_name(rng)
    while name.casefold() == taken.casefold():
        name = corpus.company_name(rng)
    return name


def dated_line(b: DraftBuilder, signed: date, template: str, *, long_form: bool) -> None:
    """A line with the signing date; ``template`` holds ``{date}`` once."""
    written = written_date(signed, long_form=long_form)
    b.line(template.format(date=written.text), date_field(SIGNING_DATE, written))


def number_line(b: DraftBuilder, label: str, number: str, *, right: bool = False) -> None:
    """A contract number; ``right`` indents it to the right half of the page."""
    indent = RIGHT_INDENT if right else ""
    b.line(f"{indent}{label}{number}", text_field(CONTRACT_NUMBER, number))


def title_line(b: DraftBuilder, title: str) -> None:
    b.line(title, text_field(TITLE, title))


def basis_lines(b: DraftBuilder, items: Sequence[str]) -> None:
    """One ``Căn cứ ...`` paragraph per item; the items hold laws, licences and mandates."""
    for item in items:
        b.line(f"Căn cứ {item}.")


def value_sentence(b: DraftBuilder, lead: str, total: int, unit: str = "đồng") -> None:
    """The value in a sentence, with the amount in words; ``unit`` is ``đồng`` or ``VNĐ``."""
    text = vnd_text(total, unit)
    b.line(
        f"{lead} {text} (Bằng chữ: {words_vnd(total)}).",
        value_field(CONTRACT_VALUE, Decimal(total), text),
        value_field(CURRENCY, "VND", unit),
    )


def value_labelled(b: DraftBuilder, label: str, total: int, unit: str = "đồng") -> None:
    """The value on a labelled line, with the amount in words after it."""
    text = vnd_text(total, unit)
    b.line(
        f"{label}: {text} (Bằng chữ: {words_vnd(total)}).",
        value_field(CONTRACT_VALUE, Decimal(total), text),
        value_field(CURRENCY, "VND", unit),
    )


def priced_lines(
    rng: random.Random, items: Sequence[str], count: int, unit: str
) -> tuple[tuple[str, ...], int]:
    """Numbered goods with a quantity and a unit price; returns the lines and their sum.

    The unit prices are not the contract value: the sum is only used for the labelled total.
    """
    lines: list[str] = []
    total = 0
    for position, item in enumerate(rng.sample(items, count), start=1):
        quantity = rng.randint(5, 80)
        price = random_vnd(rng, 50_000, 900_000)
        unit_price = vnd_text(price, "đồng")
        lines.append(f"{position}. {item}: {quantity} {unit}, đơn giá {unit_price}/{unit}.")
        total += quantity * price
    return tuple(lines), total


def value_table(b: DraftBuilder, base: int, rate: int = 10) -> int:
    """Goods or services before VAT, the VAT, and the total that is the value; returns the total."""
    vat = base * rate // 100
    total = base + vat
    b.line(f"Tiền hàng chưa có thuế: {vnd_text(base, 'đồng')}.")
    b.line(f"Thuế giá trị gia tăng ({rate}%): {vnd_text(vat, 'đồng')}.")
    text = vnd_text(total, "đồng")
    b.line(
        f"Tổng cộng đã gồm thuế: {text}. Bằng chữ: {words_vnd(total)}.",
        value_field(CONTRACT_VALUE, Decimal(total), text),
        value_field(CURRENCY, "VND", "đồng"),
    )
    return total


def payment_line(b: DraftBuilder, text: str, label: str | None = None) -> None:
    """A payment sentence; the truth is the sentence, the label (if any) is left out."""
    line = text if label is None else f"{label}: {text}"
    b.line(line, text_field(PAYMENT_TERMS, text))


def duration_line(b: DraftBuilder, label: str, text: str) -> None:
    """A duration written as words, digits or a rule (``12 tháng kể từ ngày ký``)."""
    b.line(f"{label}: {text}.", text_field(DURATION, text))


def period_line(b: DraftBuilder, label: str, start: date, end: date, *, long_form: bool) -> None:
    """A period from one date to another, each written in the chosen form."""
    first = written_date(start, long_form=long_form)
    last = written_date(end, long_form=long_form)
    b.line(
        f"{label}: từ {first.text} đến {last.text}.",
        date_field(START_DATE, first),
        date_field(END_DATE, last),
    )


def appendix_line(b: DraftBuilder, main_number: str) -> None:
    """The line that ties an appendix to its main contract (the number is the field)."""
    b.line(
        f"Phụ lục này là một phần không tách rời của hợp đồng số {main_number}.",
        text_field(APPENDIX_OF, main_number),
    )


def days_before(rng: random.Random, signed: date, low: int, high: int) -> date:
    """A seeded date ``low`` to ``high`` days before ``signed``: a basis, mandate or agreement."""
    return signed - timedelta(days=rng.randint(low, high))


def days_after(rng: random.Random, signed: date, low: int, high: int) -> date:
    """A seeded date ``low`` to ``high`` days after ``signed``: the start of a period."""
    return signed + timedelta(days=rng.randint(low, high))


def long_date(day: date) -> str:
    """A date as a basis line writes it: ``ngày 05 tháng 3 năm 2025``."""
    return written_date(day, long_form=True).text
