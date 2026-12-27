"""Tests of the wider contract families (M15-T20): registration, split and generated truth.

The wider families are tuning families written after the existing ones, so the existing
documents of a seed stay byte-identical. Their truth is checked on the generated PDF text layer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch_testkit.contract_gen import (
    ALL_FAMILIES,
    CONTRACT_FAMILIES,
    LOOK_ALIKE_FAMILIES,
    WIDE_CONTRACTS,
    WIDE_LOOK_ALIKES,
    ContractFile,
    ContractSet,
    generate_contracts,
)
from docsearch_testkit.field_truth import DURATION, PARTY_NAME, START_DATE, Split, read_fields

WIDE_NAMES: Final = tuple(family.name for family in (*WIDE_CONTRACTS, *WIDE_LOOK_ALIKES))


@pytest.fixture(scope="module")
def wide_set(tmp_path_factory: pytest.TempPathFactory) -> ContractSet:
    """One PDF, one Word file of each family; no scans."""
    folder = tmp_path_factory.mktemp("wide")
    return generate_contracts(folder, seed=15, per_family=1, scans_per_family=0)


def _text_pdf(result: ContractSet, family: str) -> Path:
    matches: list[ContractFile] = [
        item for item in result.files if item.family == family and item.source is RecordSource.TEXT
    ]
    assert len(matches) == 1, family
    return result.root / matches[0].path


def test_wide_families_come_after_the_existing_ones() -> None:
    names = [family.name for family in ALL_FAMILIES]
    existing = [family.name for family in (*CONTRACT_FAMILIES, *LOOK_ALIKE_FAMILIES)]
    first_wide = min(names.index(name) for name in WIDE_NAMES)
    assert all(names.index(name) < first_wide for name in existing)


def test_every_family_has_its_own_name() -> None:
    names = [family.name for family in ALL_FAMILIES]
    assert len(names) == len(set(names))


def test_wide_families_are_tuning() -> None:
    assert {family.split for family in (*WIDE_CONTRACTS, *WIDE_LOOK_ALIKES)} == {Split.TUNING}


def test_wide_contracts_are_generated_with_their_fields(wide_set: ContractSet) -> None:
    for family in WIDE_CONTRACTS:
        path = _text_pdf(wide_set, family.name)
        truth = read_fields(path)
        assert truth.doc_type is DocumentType.CONTRACT, family.name
        assert any(field.name == PARTY_NAME for field in truth.fields), family.name


def test_wide_look_alikes_are_generated_without_fields(wide_set: ContractSet) -> None:
    for family in WIDE_LOOK_ALIKES:
        truth = read_fields(_text_pdf(wide_set, family.name))
        assert truth.doc_type is None, family.name
        assert truth.fields == (), family.name


def test_wide_families_are_written_as_word_files_too(wide_set: ContractSet) -> None:
    for family in WIDE_CONTRACTS:
        sources = {item.source for item in wide_set.files if item.family == family.name}
        assert sources == {RecordSource.TEXT, RecordSource.WORD}, family.name


def test_bid_supply_truth_has_both_parties_and_a_term_but_no_start_date(
    wide_set: ContractSet,
) -> None:
    # M15-T39: the bidder and investor headings, and the article term; no start date is written.
    truth = read_fields(_text_pdf(wide_set, "bid_supply"))
    names = [field.value for field in truth.fields if field.name == PARTY_NAME]
    assert len(names) == 2
    assert [field.value for field in truth.fields if field.name == DURATION]
    assert not [field for field in truth.fields if field.name == START_DATE]
