# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Realism of the synthetic contracts and look-alikes (M15-T02, fix round 1).

The documents must not be easy: parties are written as blocks, payment passages sit under an
article heading, look-alikes are full papers with parties, dates and amounts, and look-alikes are
scanned like contracts. Drafts are rebuilt with the seed of the generator, so the checks read the
same paragraphs that are written to disk.
"""

from __future__ import annotations

import random
import re
from pathlib import Path

import pymupdf
import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.contract_gen import (
    WIDE_CONTRACTS,
    WIDE_LOOK_ALIKES,
    ContractSet,
    generate_contracts,
)
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_held_out_look import HELD_OUT_LOOK_ALIKES
from docsearch_testkit.contract_parts import NATIONAL_HEADER, Draft, DraftField, Family
from docsearch_testkit.contract_real_families import REAL_CONTRACTS, REAL_LOOK_ALIKES
from docsearch_testkit.contract_tuning import TUNING_CONTRACTS
from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS
from docsearch_testkit.field_truth import (
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    Split,
    read_fields,
)
from docsearch_testkit.look_alikes import (
    GUARANTEE_LOOK_ALIKES,
    SECOND_LOOK_ALIKES,
    TUNING_LOOK_ALIKES,
)

SEED = 15
ARTICLE_RE = re.compile(r"(?:Điều|ĐIỀU) \d+\. ")
PARTY_HEADING_RE = re.compile(r"BÊN [^\n]*:$")
DATE_RE = re.compile(r"ngày \d{2} tháng \d{1,2} năm \d{4}|\d{2}/\d{2}/\d{4}")
MIN_LINES = 15
MAX_LINES = 40
LOOK_ALIKE_FAMILIES: tuple[Family, ...] = (
    *TUNING_LOOK_ALIKES,
    *SECOND_LOOK_ALIKES,
    *HELD_OUT_LOOK_ALIKES,
    *WIDE_LOOK_ALIKES,
    *GUARANTEE_LOOK_ALIKES,
    *REAL_LOOK_ALIKES,
)
TUNING_FAMILIES: tuple[Family, ...] = (
    *TUNING_CONTRACTS,
    *SECOND_CONTRACTS,
    *WIDE_CONTRACTS,
    *REAL_CONTRACTS,
)
CONTRACT_FAMILIES: dict[str, Family] = {
    family.name: family for family in (*TUNING_CONTRACTS, *SECOND_CONTRACTS, *HELD_OUT_CONTRACTS)
}


@pytest.fixture(scope="module")
def scanned_set(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """One document per family, each scanned with the fast profile: contracts and look-alikes."""
    folder = tmp_path_factory.mktemp("realism")
    return generate_contracts(folder, per_family=1, scan_profiles=("poor_fax",), scans_per_family=1)


def _draft(family: Family) -> Draft:
    """The draft the generator makes for document 0 of ``family``."""
    return family.build(random.Random(f"{SEED}:{family.name}:0"))


def _field(draft: Draft, name: str, index: int = 0) -> DraftField | None:
    for item in draft.fields:
        if item.name == name and item.index == index:
            return item
    return None


def _has_article(paragraph: str) -> bool:
    return ARTICLE_RE.match(paragraph) is not None


@pytest.mark.parametrize("name", ["sale", "lease", "freight", "loan"])
def test_block_party_name_and_tax_code_sit_in_different_paragraphs(name: str) -> None:
    draft = _draft(CONTRACT_FAMILIES[name])
    for index in (0, 1):
        party = _field(draft, PARTY_NAME, index)
        tax = _field(draft, PARTY_TAX_CODE, index)
        if party is None or tax is None:
            continue
        assert party.paragraph != tax.paragraph, (name, index)


@pytest.mark.parametrize("name", ["sale", "loan"])
def test_name_stands_below_the_role_heading(name: str) -> None:
    draft = _draft(CONTRACT_FAMILIES[name])
    role = _field(draft, PARTY_ROLE, 0)
    party = _field(draft, PARTY_NAME, 0)
    assert role is not None and party is not None
    assert party.paragraph == role.paragraph + 1
    assert draft.paragraphs[role.paragraph].endswith(":")


def test_sale_puts_the_address_before_the_tax_code() -> None:
    draft = _draft(CONTRACT_FAMILIES["sale"])
    tax = _field(draft, PARTY_TAX_CODE, 0)
    assert tax is not None
    assert draft.paragraphs[tax.paragraph - 1].startswith("Địa chỉ:")


@pytest.mark.parametrize("name", ["lease", "freight"])
def test_tax_code_comes_before_the_address(name: str) -> None:
    draft = _draft(CONTRACT_FAMILIES[name])
    tax = _field(draft, PARTY_TAX_CODE, 0)
    assert tax is not None
    assert draft.paragraphs[tax.paragraph + 1].startswith("Địa chỉ:")


def test_freight_defines_the_role_after_the_name() -> None:
    draft = _draft(CONTRACT_FAMILIES["freight"])
    role = _field(draft, PARTY_ROLE, 0)
    party = _field(draft, PARTY_NAME, 0)
    assert role is not None and party is not None
    text = draft.paragraphs[party.paragraph]
    assert role.paragraph == party.paragraph
    assert text.index(party.raw) < text.index(role.raw)
    assert "sau đây gọi là" in text


@pytest.mark.parametrize("name", ["service", "labour", "loan"])
def test_payment_passage_follows_an_article_heading(name: str) -> None:
    draft = _draft(CONTRACT_FAMILIES[name])
    payment = _field(draft, PAYMENT_TERMS)
    assert payment is not None
    heading = draft.paragraphs[payment.paragraph - 1]
    assert _has_article(heading), heading
    assert ":" not in heading
    assert len(heading) <= 80
    assert draft.paragraphs[payment.paragraph] == payment.raw
    assert any(_has_article(p) for p in draft.paragraphs[: payment.paragraph - 1])
    assert any(_has_article(p) for p in draft.paragraphs[payment.paragraph + 1 :])


def test_look_alikes_are_15_to_40_lines_long(scanned_set: ContractSet) -> None:
    look_alikes = [item for item in scanned_set.files if item.doc_type is None]
    checked = 0
    for item in look_alikes:
        if item.source is not RecordSource.TEXT:
            continue
        doc = pymupdf.open(str(scanned_set.root / item.path))
        try:
            lines = [line for page in doc for line in page.get_text().splitlines() if line.strip()]
        finally:
            doc.close()
        assert MIN_LINES <= len(lines) <= MAX_LINES, (item.path, len(lines))
        checked += 1
    assert checked == len(LOOK_ALIKE_FAMILIES) * 1


def test_two_look_alikes_name_the_contract_in_capitals() -> None:
    named = {
        family.name
        for family in LOOK_ALIKE_FAMILIES
        if any("HỢP ĐỒNG" in p for p in _draft(family).paragraphs)
    }
    assert {"acceptance_minutes", "liquidation_minutes"} <= named


def test_look_alikes_have_parties_a_date_and_an_amount() -> None:
    for name in ("acceptance_minutes", "payment_request", "liquidation_minutes", "purchase_order"):
        family = next(item for item in LOOK_ALIKE_FAMILIES if item.name == name)
        paragraphs = _draft(family).paragraphs
        headings = [p for p in paragraphs if PARTY_HEADING_RE.match(p)]
        assert len(headings) >= 2, name
        assert any(DATE_RE.search(p) for p in paragraphs), name
        assert any("đồng" in p for p in paragraphs), name


def test_look_alike_tax_codes_fail_the_check_digit() -> None:
    seen = 0
    for family in LOOK_ALIKE_FAMILIES:
        for paragraph in _draft(family).paragraphs:
            prefix = "Mã số thuế: "
            if paragraph.startswith(prefix):
                assert not is_valid_tax_code(paragraph[len(prefix) :].rstrip(".")), family.name
                seen += 1
    assert seen >= 4


def test_three_look_alikes_and_one_held_out_contract_carry_the_national_header() -> None:
    with_header = [
        family.name
        for family in LOOK_ALIKE_FAMILIES
        if _draft(family).paragraphs[: len(NATIONAL_HEADER)] == NATIONAL_HEADER
    ]
    assert len(with_header) >= 3
    held_out_contracts = {
        family.name
        for family in HELD_OUT_CONTRACTS
        if _draft(family).paragraphs[: len(NATIONAL_HEADER)] == NATIONAL_HEADER
    }
    assert held_out_contracts == {"framework_supply", "software_development", "machine_rental"}


def test_look_alike_scans_exist_and_carry_no_fields(scanned_set: ContractSet) -> None:
    scans = [
        item
        for item in scanned_set.files
        if item.source is RecordSource.SCAN and item.doc_type is None
    ]
    assert {item.family for item in scans} == {family.name for family in LOOK_ALIKE_FAMILIES}
    for item in scans:
        path = scanned_set.root / item.path
        truth = read_fields(path)
        assert truth.fields == ()
        assert truth.doc_type is None
        doc = pymupdf.open(str(path))
        try:
            layers = [page.get_text().strip() for page in doc]
        finally:
            doc.close()
        assert "".join(layers) == "", item.path


def test_scans_per_family_counts_look_alikes_too(scanned_set: ContractSet) -> None:
    tuning = scanned_set.count(Split.TUNING, RecordSource.SCAN)
    held = scanned_set.count(Split.HELD_OUT, RecordSource.SCAN)
    assert tuning == (
        len(TUNING_FAMILIES)
        + len(TUNING_LOOK_ALIKES)
        + len(SECOND_LOOK_ALIKES)
        + len(WIDE_LOOK_ALIKES)
        + len(GUARANTEE_LOOK_ALIKES)
        + len(REAL_LOOK_ALIKES)
    )
    assert held == len(HELD_OUT_CONTRACTS) + len(HELD_OUT_LOOK_ALIKES)
    contract_scans = [
        item
        for item in scanned_set.files
        if item.source is RecordSource.SCAN and item.doc_type is DocumentType.CONTRACT
    ]
    assert len(contract_scans) == len(TUNING_FAMILIES) + len(HELD_OUT_CONTRACTS)


def test_scan_folder_is_next_to_the_split(scanned_set: ContractSet) -> None:
    for item in scanned_set.files:
        if item.source is RecordSource.SCAN:
            assert Path(item.path).parts[1] == "scans", item.path
