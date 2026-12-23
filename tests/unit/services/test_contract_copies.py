"""Contract copies on the tuning set (M15-T22, D-117): a Word file and a PDF of one contract are two
rows, each with one copy, and each file's detail names the other.

The pairs come from the sidecar truth (the same contract in both files), never from the code
under test. The tuning set is indexed once per module.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_lists import ListSort
from docsearch.services.contracts import ContractService
from tests.support.contract_index import (
    KnownContract,
    index_contracts,
    truth_copy_counts,
    truth_copy_groups,
    truth_copy_key,
)
from tests.support.invoice_index import Connect, migrated_connector

ALL = ContractQuery(limit=1000)


@pytest.fixture(scope="module")
def work(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("contract_copies")


@pytest.fixture(scope="module")
def connect(work: Path) -> Connect:
    return migrated_connector(work / "index.db")


@pytest.fixture(scope="module")
def known(work: Path, connect: Connect) -> tuple[KnownContract, ...]:
    return index_contracts(work / "docs", connect)


@pytest.fixture(scope="module")
def service(connect: Connect) -> ContractService:
    return ContractService(connect, index_exists=lambda: True)


@pytest.fixture(scope="module")
def pairs(known: tuple[KnownContract, ...]) -> tuple[tuple[KnownContract, KnownContract], ...]:
    """The contracts with a Word file and a PDF that are copies, from the truth.

    A contract without an amount, a currency or two parties has no copy key: its files are not
    copies of each other (D-117) and are left out here.
    """
    groups = [group for group in truth_copy_groups(known) if len(group) == 2]
    assert groups and all(truth_copy_key(group[0]) is not None for group in groups)
    return tuple((group[0], group[1]) for group in groups)


def test_each_file_of_a_contract_names_the_other_file(
    service: ContractService, pairs: tuple[tuple[KnownContract, KnownContract], ...]
) -> None:
    for first, second in pairs:
        for item, other in ((first, second), (second, first)):
            detail = service.show(item.record_id)

            assert detail is not None
            assert [(copy.id, copy.path) for copy in detail.copies] == [
                (other.record_id, other.path)
            ]
            assert detail.row.summary.copies == 1


def test_a_file_without_a_copy_key_has_no_copy(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    keyless = [item for item in known if truth_copy_key(item) is None]
    assert keyless, "the set has contracts without an amount, currency or two parties"

    for item in keyless:
        detail = service.show(item.record_id)
        assert detail is not None
        assert detail.copies == () and detail.row.summary.copies == 0


def test_every_row_of_the_list_counts_the_copies_the_truth_gives(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    expected = truth_copy_counts(known)
    listed = service.list(ALL).items

    assert len(listed) == len(known)
    assert {row.summary.id: row.summary.copies for row in listed} == expected


def test_show_by_path_gives_the_same_copies(
    service: ContractService, pairs: tuple[tuple[KnownContract, KnownContract], ...]
) -> None:
    first, second = pairs[0]

    by_path = service.show_by_path(first.path)
    by_id = service.show(first.record_id)

    assert by_path is not None and by_id is not None
    assert by_path.copies == by_id.copies
    assert [copy.path for copy in by_path.copies] == [second.path]


def test_the_copy_count_is_the_same_in_every_sort(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    expected = truth_copy_counts(known)
    for sort in ListSort:
        page = service.list(ContractQuery(sort=sort, limit=1000))
        assert len(page.items) == len(known)
        assert {row.summary.id: row.summary.copies for row in page.items} == expected, sort.value
