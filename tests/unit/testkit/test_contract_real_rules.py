"""Rules of the realistic tuning contracts (M15-T46): dates, openings, letters, wages, signers.

Each rule is a plain function of the text, so the same checks can run on earlier documents.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from docsearch_testkit.contract_parts import Draft, Family
from docsearch_testkit.contract_real_families import REAL_CONTRACTS
from docsearch_testkit.field_truth import PARTY_NAME, SIGNING_DATE, START_DATE
from tests.unit.testkit.test_contract_real import (
    CONTRACT_CASES,
    CONTRACT_IDS,
    _draw,
    _fields,
    _text,
)

LONG_DATE_RE = re.compile(r"(\d{1,2}) tháng (\d{1,2}) năm (\d{4})")
SHORT_DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
OPENING = "các bên gồm:"
PARTY_START_RE = re.compile(r"(?i)bên [ab]\b|sau đây gọi là")
MAX_START_DAYS = 60
MAX_MONTHLY_WAGE_PATTERN = r"Mức lương[^\n]*\d{1,3}(?:\.\d{3})+ đồng"
WAGE_FAMILIES: tuple[str, ...] = ("real_employment_fixed", "real_employment_trial")


def dates_in(line: str) -> list[date]:
    """Every date printed on a line, long form (``ngày 05 tháng 3 năm 2025``) or short."""
    found = [date(int(y), int(m), int(d)) for d, m, y in LONG_DATE_RE.findall(line)]
    found += [date(int(y), int(m), int(d)) for d, m, y in SHORT_DATE_RE.findall(line)]
    return found


def late_basis_lines(text: str, signed: date) -> list[str]:
    """Basis, licence and mandate lines that print a date after the signing date."""
    late = []
    for line in text.split("\n"):
        if (line.startswith("Căn cứ") or "Người ký theo" in line) and any(
            found > signed for found in dates_in(line)
        ):
            late.append(line)
    return late


def late_starts(signed: date, start: date) -> bool:
    """True when a period starts before the signing date or more than sixty days after it."""
    return not signed <= start <= signed + timedelta(days=MAX_START_DAYS)


def opening_violations(text: str) -> list[str]:
    """The line after each ``các bên gồm:`` that does not begin a party."""
    lines = text.split("\n")
    bad = []
    for index, line in enumerate(lines):
        if OPENING in line:
            following = next((item for item in lines[index + 1 :] if item.strip()), "")
            if not PARTY_START_RE.search(following):
                bad.append(following)
    return bad


def unintroduced_letters(text: str) -> set[str]:
    """Letters used after Điều 1 (articles, signatures) that no party block introduces."""
    lines = text.split("\n")
    first_article = next(i for i, line in enumerate(lines) if line.startswith("Điều 1."))
    head = [line for line in lines[:first_article] if not line.startswith("Căn cứ")]
    body = lines[first_article:]
    missing: set[str] = set()
    for letter in ("A", "B"):
        pattern = re.compile(rf"(?i)\bbên {letter}\b")
        used = any(pattern.search(line) for line in body)
        if used and not any(pattern.search(line) for line in head):
            missing.add(letter)
    return missing


def signature_names(text: str) -> list[str]:
    """The name printed under a signature note (``(Ký, ghi rõ họ tên...)``), if any."""
    lines = [line for line in text.split("\n") if line.strip()]
    names = []
    for index, line in enumerate(lines[:-1]):
        if line.startswith("(Ký"):
            following = lines[index + 1]
            if not re.match(r"ĐẠI DIỆN|BÊN [AB]|\(Ký", following):
                names.append(following)
    return names


def representatives(text: str) -> set[str]:
    return set(re.findall(r"Đại diện: ([^.\n]+)\. Chức vụ", text))


def _signed(draft: Draft) -> date:
    (item,) = _fields(draft, SIGNING_DATE)
    assert isinstance(item.value, date)
    return item.value


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_basis_licence_and_mandate_dates_come_before_signing(family: Family, n: int) -> None:
    draft = _draw(family, n)
    assert late_basis_lines(_text(draft), _signed(draft)) == [], family.name


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_period_starts_within_sixty_days_after_signing(family: Family, n: int) -> None:
    draft = _draw(family, n)
    signed = _signed(draft)
    for item in _fields(draft, START_DATE):
        assert isinstance(item.value, date)
        assert not late_starts(signed, item.value), (family.name, item.raw)


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_line_after_the_opening_begins_a_party(family: Family, n: int) -> None:
    assert opening_violations(_text(_draw(family, n))) == [], family.name


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_every_letter_used_is_introduced_in_the_party_block(family: Family, n: int) -> None:
    assert unintroduced_letters(_text(_draw(family, n))) == set(), family.name


@pytest.mark.parametrize("family", WAGE_FAMILIES)
def test_employment_contracts_print_a_wage(family: str) -> None:
    text = _text(_draw(next(item for item in REAL_CONTRACTS if item.name == family)))
    assert re.search(MAX_MONTHLY_WAGE_PATTERN, text), family


def test_signers_are_named_in_at_least_half_and_match_the_representative() -> None:
    named = 0
    for family in REAL_CONTRACTS:
        draft = _draw(family)
        text = _text(draft)
        signers = signature_names(text)
        if not signers:
            continue
        named += 1
        person_names = {item.value for item in _fields(draft, PARTY_NAME) if item.index == 1}
        allowed = representatives(text) | person_names
        assert set(signers) <= allowed, (family.name, signers)
    assert named * 2 >= len(REAL_CONTRACTS), named


@pytest.mark.parametrize("family", WAGE_FAMILIES)
def test_a_person_signs_as_himself_without_a_seal(family: str) -> None:
    text = _text(_draw(next(item for item in REAL_CONTRACTS if item.name == family)))
    assert "BÊN B (NGƯỜI LAO ĐỘNG)\n(Ký, ghi rõ họ tên)\n" in text, family
