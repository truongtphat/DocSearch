"""Checks of the held-out and gate contracts (M15-T43): parts, truth, bytes.

Three draws of every held-out and gate contract are written to a temporary folder with no scans.
The checks read the drafts, the PDF text layer and the Word text; the contract reader is never
run here. Each draw must print the parts a Vietnamese contract needs (title, number, date, two
parties with role, name, address, tax code and representative, numbered articles, value, payment
terms and signature lines), every printed passage must be in its truth, every tax code must fail
the checksum, and the same seed must give the same bytes. Failure messages name draws by number.
"""

from __future__ import annotations

import calendar
import random
import re
from datetime import date
from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.document_fields import RecordSource
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.contract_gate import GATE_CONTRACTS
from docsearch_testkit.contract_gen import ContractSet, generate_contracts
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_parts import Draft, DraftField, Family, collapse
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    TITLE,
    Split,
    read_fields,
)
from tests.unit.testkit.contract_probe import (
    CURRENCY_OF,
    _docx_text,
    _parse_amount,
    _parse_date,
    _pdf_pages,
)

SEED: Final = 15
DRAWS: Final = 3
CONTRACTS: Final[tuple[Family, ...]] = (*HELD_OUT_CONTRACTS, *GATE_CONTRACTS)
NO_VALUE: Final = frozenset({"gt_partnership"})  # the one draft with no fixed value
ARTICLE: Final = re.compile(r"^(?:Điều|ĐIỀU|Article) \d+\. ", re.MULTILINE)
ADDRESS: Final = re.compile(r"Địa chỉ|Trụ sở|Registered address|Address", re.IGNORECASE)
REPRESENTATIVE: Final = re.compile(r"Đại diện|Represented by|Người đại diện", re.IGNORECASE)
SIGNATURE: Final = re.compile(r"\(Ký|\(Signature", re.IGNORECASE)
TAX_LINE: Final = re.compile(
    r"(?:Mã số thuế|mã số thuế|Tax identification number|Tax code)"
    r"[^:\d]*:?\s?([0-9][0-9 ]{8,}[0-9])"
)
ENGLISH_DATE: Final = re.compile(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})")
PARTY_LETTER_IN_BRACKETS: Final = re.compile(r"\((?:Bên|BÊN|Party|PARTY) [A-Z]\)")
PARTY_LETTER_FIRST: Final = re.compile(r"^(?:Bên|BÊN|Party|PARTY) [A-Z] \(")
BRACKETED: Final = re.compile(r"\(([^)]*)\)")
LABEL_BEFORE: Final = re.compile(r"^[^.]{1,40}:\s")


@pytest.fixture(scope="module")
def drawn(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """Three draws of every held-out and gate contract, no scans."""
    folder = tmp_path_factory.mktemp("held_out_gate")
    return generate_contracts(
        folder,
        per_family=DRAWS,
        scans_per_family=0,
        splits=(Split.HELD_OUT, Split.GATE),
    )


def _draft(family: Family, draw: int) -> Draft:
    return family.build(random.Random(f"{SEED}:{family.name}:{draw}"))


def _named(draft: Draft, name: str, index: int = 0) -> DraftField | None:
    for item in draft.fields:
        if item.name == name and item.index == index:
            return item
    return None


def _missing_parts(draft: Draft) -> list[str]:
    """The parts of step 3 that the draft does not print, as short labels."""
    text = "\n".join(draft.paragraphs)
    missing: list[str] = []
    if _named(draft, TITLE) is None:
        missing.append("title")
    if _named(draft, CONTRACT_NUMBER) is None and _named(draft, APPENDIX_OF) is None:
        missing.append("number (or the main contract of an appendix)")
    if _named(draft, SIGNING_DATE) is None:
        missing.append("signing date")
    for index in (0, 1):
        for name in (PARTY_ROLE, PARTY_NAME, PARTY_TAX_CODE):
            if _named(draft, name, index) is None:
                missing.append(f"{name} of party {index}")
    if len(ADDRESS.findall(text)) < 2:
        missing.append("address of each party")
    if len(REPRESENTATIVE.findall(text)) < 2:
        missing.append("representative of each party")
    if len(ARTICLE.findall(text)) < 3:
        missing.append("numbered articles")
    if _named(draft, PAYMENT_TERMS) is None:
        missing.append("payment terms")
    if len(SIGNATURE.findall(text)) < 2:
        missing.append("signature lines")
    return missing


def _has_value(draft: Draft) -> bool:
    return _named(draft, CONTRACT_VALUE) is not None and _named(draft, CURRENCY) is not None


def _positions() -> list[tuple[int, int]]:
    return [(position, draw) for position in range(len(CONTRACTS)) for draw in range(DRAWS)]


@pytest.mark.parametrize(("position", "draw"), _positions())
def test_each_draw_prints_the_parts_of_a_contract(position: int, draw: int) -> None:
    family = CONTRACTS[position]
    draft = _draft(family, draw)
    assert _missing_parts(draft) == [], f"draw {position}.{draw}"
    if family.name not in NO_VALUE:
        assert _has_value(draft), f"draw {position}.{draw}: value"


@pytest.mark.parametrize(("position", "draw"), _positions())
def test_each_draw_prints_its_tax_codes_and_they_fail_the_checksum(
    position: int, draw: int
) -> None:
    draft = _draft(CONTRACTS[position], draw)
    codes: list[str] = []
    for paragraph in draft.paragraphs:
        codes += [found.group(1) for found in TAX_LINE.finditer(paragraph)]
    codes += [str(item.value) for item in draft.fields if item.name == PARTY_TAX_CODE]
    assert codes, f"draw {position}.{draw}: no tax code"
    for code in codes:
        assert not is_valid_tax_code(code), f"draw {position}.{draw}"


@pytest.mark.parametrize(("position", "draw"), _positions())
def test_party_role_passage_leaves_out_the_party_letter(position: int, draw: int) -> None:
    """Tuning convention: a role is its descriptor; ``(Bên A)`` is not part of the passage."""
    draft = _draft(CONTRACTS[position], draw)
    for item in draft.fields:
        if item.name != PARTY_ROLE:
            continue
        where = f"draw {position}.{draw} party {item.index}"
        assert not PARTY_LETTER_IN_BRACKETS.search(item.raw), where
        assert not PARTY_LETTER_FIRST.match(item.raw), where
        for inside in BRACKETED.findall(item.raw):
            assert inside.isascii(), f"{where}: Vietnamese text in brackets"


@pytest.mark.parametrize(("position", "draw"), _positions())
def test_payment_passage_is_one_sentence_without_its_label(position: int, draw: int) -> None:
    """Tuning convention: a single-line payment passage ends with a full stop, no label."""
    item = _named(_draft(CONTRACTS[position], draw), PAYMENT_TERMS)
    assert item is not None, f"draw {position}.{draw}"
    assert "\n" not in item.raw, f"draw {position}.{draw}"
    assert item.raw.endswith("."), f"draw {position}.{draw}"
    assert not LABEL_BEFORE.match(item.raw), f"draw {position}.{draw}"


def test_every_passage_is_in_its_page_or_word_text(drawn: ContractSet) -> None:
    checked = 0
    for number, item in enumerate(drawn.files):
        if item.source is RecordSource.SCAN:
            continue
        path = drawn.root / item.path
        if item.source is RecordSource.WORD:
            text = collapse(_docx_text(path))
            pages = [text]
        else:
            pages = [collapse(page) for page in _pdf_pages(path)]
        for field in read_fields(path).fields:
            current = pages[field.page - 1]
            following = pages[field.page] if field.page < len(pages) else ""
            assert collapse(field.raw) in f"{current} {following}", (number, field.name)
            checked += 1
    assert checked > 150


def test_value_and_currency_agree_with_their_passages(drawn: ContractSet) -> None:
    checked = 0
    for number, item in enumerate(drawn.files):
        if item.source is RecordSource.SCAN:
            continue
        for field in read_fields(drawn.root / item.path).fields:
            if field.name == CONTRACT_VALUE:
                assert _parse_amount(field.raw) == field.value, (number, field.index)
                checked += 1
            if field.name == CURRENCY:
                assert CURRENCY_OF[field.raw] == field.value, (number, field.index)
            if isinstance(field.value, date):
                assert _date_of(field.raw) == field.value, (number, field.name)
                checked += 1
    assert checked > 40


def _date_of(raw: str) -> date:
    """The date of a passage: Vietnamese long or short form, or an English ``March 3, 2026``."""
    found = ENGLISH_DATE.search(raw)
    if found is None:
        return _parse_date(raw)
    month = list(calendar.month_name).index(found[1])
    return date(int(found[3]), month, int(found[2]))


def test_every_tax_code_field_fails_the_checksum(drawn: ContractSet) -> None:
    seen = 0
    for number, item in enumerate(drawn.files):
        if item.source is RecordSource.SCAN:
            continue
        for field in read_fields(drawn.root / item.path).fields:
            if field.name == PARTY_TAX_CODE:
                assert not is_valid_tax_code(str(field.value)), number
                seen += 1
    assert seen >= 2 * DRAWS * len(CONTRACTS)


def _tree(root: Path) -> dict[str, bytes]:
    """Every file under ``root`` (documents, sidecars and the set file), by relative path."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_same_seed_gives_the_same_bytes(tmp_path: Path, drawn: ContractSet) -> None:
    again = generate_contracts(
        tmp_path / "again",
        per_family=DRAWS,
        scans_per_family=0,
        splits=(Split.HELD_OUT, Split.GATE),
    )
    first = _tree(drawn.root)
    assert first and first == _tree(again.root)
