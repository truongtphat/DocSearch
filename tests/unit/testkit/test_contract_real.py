"""Tests of the realistic tuning contracts (M15-T46): contents, truth, tags, pages and bytes.

They read drawn documents of the tuning split only; no real document and no held-out family.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.contract_gen import (
    ALL_FAMILIES,
    NOT_LEARNED_YET,
    ContractSet,
    generate_contracts,
)
from docsearch_testkit.contract_parts import Draft, DraftField, Family
from docsearch_testkit.contract_real_families import (
    REAL_CONTRACTS,
    REAL_FAMILIES,
    REAL_LOOK_ALIKES,
    REAL_TAGS,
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
    Split,
)
from tests.unit.testkit.contract_probe import (
    CURRENCY_OF,
    _collapse,
    _parse_amount,
    _parse_date,
    _pdf_pages,
)

SEED = 15
DRAWS = 3
KINDS_WITHOUT_VALUE: frozenset[str] = frozenset(
    {
        "real_framework_supply",
        "real_framework_service",
        "real_employment_fixed",
        "real_employment_trial",
    }
)
MAX_FAMILIES_PER_SENTENCE = 3
MAX_SHARED_SENTENCES = 12
MIN_SENTENCE_CHARS = 40
FIXED_STARTS: tuple[str, ...] = (
    "Căn cứ",
    "CỘNG HÒA",
    "Độc lập",
    "Thành phố",
    "Hôm nay",
    "Số",
)
FIXED_PARTS: tuple[str, ...] = ("ĐẠI DIỆN", "Địa chỉ", "Mã số thuế", "Tên ", "Đại diện", "Chức vụ")
TAX_RE = re.compile(r"Mã số thuế[^:]*: ([\d ]{10,})")


def _draw(family: Family, n: int = 0) -> Draft:
    return family.build(random.Random(f"{SEED}:{family.name}:{n}"))


def _has(draft: Draft, name: str, index: int = 0) -> bool:
    return any(item.name == name and item.index == index for item in draft.fields)


def _fields(draft: Draft, name: str) -> list[DraftField]:
    return [item for item in draft.fields if item.name == name]


def _text(draft: Draft) -> str:
    return "\n".join(draft.paragraphs)


def _is_fixed_form(sentence: str) -> bool:
    """Law, habit and form text: basis lines, national heading, place and signature lines."""
    return sentence.startswith(FIXED_STARTS) or any(part in sentence for part in FIXED_PARTS)


def _sentences(draft: Draft) -> set[str]:
    """The body sentences of a draw; law and habit wording is not a copy and is left out."""
    parts = re.split(r"(?<=[.;:])\s+", _text(draft).replace("\n", " "))
    cleaned = {part.strip() for part in parts}
    return {
        part for part in cleaned if len(part) >= MIN_SENTENCE_CHARS and not _is_fixed_form(part)
    }


CONTRACT_CASES = [(family, n) for family in REAL_CONTRACTS for n in range(DRAWS)]
CONTRACT_IDS = [f"{family.name}-{n}" for family, n in CONTRACT_CASES]


def test_families_come_last_and_not_learned_yet_names_tuning_families() -> None:
    assert len(REAL_CONTRACTS) >= 12
    assert len(REAL_LOOK_ALIKES) == 3
    assert ALL_FAMILIES[-len(REAL_FAMILIES) :] == REAL_FAMILIES
    assert all(family.name.startswith("real_") for family in REAL_FAMILIES)
    assert all(family.name.startswith("real_look_") for family in REAL_LOOK_ALIKES)
    assert all(family.split is Split.TUNING for family in REAL_FAMILIES)
    tuning = {family.name for family in ALL_FAMILIES if family.split is Split.TUNING}
    assert set(NOT_LEARNED_YET) <= tuning
    names = [family.name for family in ALL_FAMILIES]
    assert len(names) == len(set(names))


def test_every_tag_is_in_two_or_more_families() -> None:
    assert set(REAL_TAGS) == {family.name for family in REAL_CONTRACTS}
    counts = Counter(tag for tags in REAL_TAGS.values() for tag in tags.split())
    assert counts, "no tags"
    assert {tag: count for tag, count in counts.items() if count < 2} == {}


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_contract_has_the_blocks_of_a_signed_one(family: Family, n: int) -> None:
    draft = _draw(family, n)
    text = _text(draft)
    assert draft.doc_type is DocumentType.CONTRACT
    title = _fields(draft, TITLE)
    assert len(title) == 1 and "HỢP ĐỒNG" in title[0].value
    assert len(_fields(draft, CONTRACT_NUMBER)) == 1
    assert len(_fields(draft, SIGNING_DATE)) == 1
    for index in (0, 1):
        for name in (PARTY_NAME, PARTY_ROLE, PARTY_TAX_CODE):
            assert _has(draft, name, index), (name, index)
    parties = [item.value.casefold() for item in _fields(draft, PARTY_NAME)]
    assert len(set(parties)) == 2, parties
    assert text.lower().count("địa chỉ") >= 2
    assert text.count("Chức vụ:") >= 2
    assert "ĐẠI DIỆN BÊN A" in text
    assert "ĐẠI DIỆN BÊN B" in text or "BÊN B (NGƯỜI LAO ĐỘNG)" in text
    assert "Điều 1." in text
    assert len(_fields(draft, PAYMENT_TERMS)) == 1
    assert _has(draft, DURATION) or _has(draft, START_DATE)
    assert _has(draft, CONTRACT_VALUE) is (family.name not in KINDS_WITHOUT_VALUE)


@pytest.mark.parametrize(("family", "n"), CONTRACT_CASES, ids=CONTRACT_IDS)
def test_every_passage_stands_in_the_text_and_agrees_with_its_value(family: Family, n: int) -> None:
    draft = _draw(family, n)
    joined = _collapse(_text(draft))
    for item in draft.fields:
        assert _collapse(item.raw) in joined, (family.name, item.name)
        if item.name == CONTRACT_VALUE:
            assert _parse_amount(item.raw) == item.value, (family.name, item.raw)
        elif item.name in (SIGNING_DATE, START_DATE, END_DATE):
            assert _parse_date(item.raw) == item.value, (family.name, item.raw)
        elif item.name == CURRENCY:
            assert CURRENCY_OF[item.raw] == item.value, (family.name, item.raw)
        elif item.name == PAYMENT_TERMS:
            assert item.raw.endswith("."), (family.name, item.raw)
            assert not item.raw.startswith(("Thanh toán:", "Điều kiện thanh toán:"))


@pytest.mark.parametrize("family", REAL_CONTRACTS, ids=lambda item: item.name)
def test_title_and_appendix_name_their_contract(family: Family) -> None:
    draft = _draw(family)
    title = _fields(draft, TITLE)[0].value
    assert "HỢP ĐỒNG" in title or "PHỤ LỤC" in title
    assert _has(draft, APPENDIX_OF) is family.name.startswith("real_appendix")


def test_tax_codes_fail_the_checksum() -> None:
    for family, n in CONTRACT_CASES:
        draft = _draw(family, n)
        for item in _fields(draft, PARTY_TAX_CODE):
            assert not is_valid_tax_code(item.value.replace(" ", "")), family.name
    for family in REAL_LOOK_ALIKES:
        for line in _draw(family).paragraphs:
            for code in TAX_RE.findall(line):
                assert not is_valid_tax_code(code.replace(" ", "")), family.name


@pytest.mark.parametrize("family", REAL_LOOK_ALIKES, ids=lambda item: item.name)
def test_look_alike_names_a_contract_and_has_no_fields(family: Family) -> None:
    draft = _draw(family)
    assert draft.doc_type is None
    assert draft.fields == ()
    text = _text(draft).lower()
    assert "hợp đồng" in text
    assert re.search(r"\d{2}/\d{2}/\d{4}|ngày \d{2} tháng", text), family.name
    assert re.search(r"\d{1,3}(?:\.\d{3})+ đồng", text), family.name


def test_shared_sentences_are_few_and_never_in_many_families() -> None:
    owners: dict[str, set[str]] = {}
    for family in REAL_CONTRACTS:
        for n in range(DRAWS):
            for sentence in _sentences(_draw(family, n)):
                owners.setdefault(sentence, set()).add(family.name)
    shared = {sentence: names for sentence, names in owners.items() if len(names) >= 2}
    worst = max((len(names) for names in shared.values()), default=0)
    assert worst <= MAX_FAMILIES_PER_SENTENCE, worst
    assert len(shared) <= MAX_SHARED_SENTENCES, len(shared)


@pytest.fixture(scope="module")
def real_set(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """One draw of every tuning family, text and Word only: shared by the byte and page tests."""
    folder = tmp_path_factory.mktemp("real")
    return generate_contracts(
        folder, per_family=1, scans_per_family=0, splits=(Split.TUNING,), seed=SEED
    )


def _real_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("real_*"))
        if path.is_file()
    }


def test_same_seed_gives_the_same_bytes(tmp_path: Path, real_set: ContractSet) -> None:
    again = generate_contracts(
        tmp_path / "again", per_family=1, scans_per_family=0, splits=(Split.TUNING,), seed=SEED
    )
    first, second = _real_tree(real_set.root), _real_tree(again.root)
    assert first == second
    assert sum(name.endswith(".pdf") for name in first) == len(REAL_FAMILIES)
    assert sum(name.endswith(".docx") for name in first) == len(REAL_FAMILIES)


def test_contracts_run_two_to_five_pages(real_set: ContractSet) -> None:
    pages = {
        item.family: len(_pdf_pages(real_set.root / item.path))
        for item in real_set.files
        if item.family.startswith("real_") and item.source is RecordSource.TEXT
    }
    contract_pages = {name: pages[name] for name in (f.name for f in REAL_CONTRACTS)}
    assert all(2 <= count <= 5 for count in contract_pages.values()), contract_pages
    assert all(count >= 1 for count in pages.values())
