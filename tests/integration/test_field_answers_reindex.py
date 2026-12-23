"""Answers to read fields through the real indexer and field pass (M15-T10, D-114, D-116).

Fictional contracts are indexed and read, answered through the service, then indexed and read
again: unchanged, by newer rules, with the parties in another order, and with other content.
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.common.errors import FieldAnswerError
from docsearch.config.settings import Settings
from docsearch.domain.contract_query import ContractDetail, ContractQuery
from docsearch.domain.document_fields import FieldState, ReadField
from docsearch.domain.document_lists import CONTRACT_VALUE, PARTY_NAME, REPEATED_FIELDS, TITLE
from docsearch.domain.enums import RunKind
from docsearch.fields.base import RULES_VERSION, DocumentReaderRegistry, DocumentText
from docsearch.fields.contracts import ContractReader
from docsearch.services.contracts import ContractService
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.field_pass import FieldPass
from docsearch.services.indexing import IndexingService
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import Split
from tests.support.invoice_index import Connect, migrated_connector

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
NEW_VALUE = Decimal("123456789")


class SwappedParties(ContractReader):
    """Newer rules that read the two parties in the other order."""

    def read(self, doc: DocumentText) -> Sequence[ReadField]:  # type: ignore[override]
        return tuple(
            replace(item, index=1 - item.index) if item.name in REPEATED_FIELDS else item
            for item in super().read(doc)
        )


class Desk:
    """One contract file in a folder, its index and the two services."""

    def __init__(self, folder: Path, source: Path) -> None:
        self.file = folder / "docs" / "contract.docx"
        self.file.parent.mkdir()
        shutil.copyfile(source, self.file)
        self.connect: Connect = migrated_connector(folder / "index.db")
        self.contracts = ContractService(self.connect, index_exists=lambda: True)
        self.answers = FieldAnswerService(self.connect, index_exists=lambda: True, now=lambda: NOW)
        self.index()

    def index(
        self, rules_version: int = RULES_VERSION, reader: ContractReader | None = None
    ) -> int:
        """The real index run, then the real field pass; returns how many files it read."""
        settings = Settings(roots=(self.file.parent,))
        IndexingService(settings, connect=self.connect).run(RunKind.MANUAL)
        readers = DocumentReaderRegistry((reader or ContractReader(),))
        return FieldPass(self.connect, readers, rules_version=rules_version).run().read

    def detail(self) -> ContractDetail:
        found = self.contracts.show_by_path(self.file)
        assert found is not None
        return found

    def state(self, name: str, index: int = 0) -> FieldState:
        field = self.detail().stored.record.get(name, index)
        assert field is not None
        return field.state


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Two fictional Word contracts, each with a value and two parties."""
    root = tmp_path_factory.mktemp("answer_sources")
    result = generate_contracts(root, per_family=1, scans_per_family=0, splits=(Split.TUNING,))
    named = {item.family: root / item.path for item in result.files if item.path.endswith(".docx")}
    return named["sale"], named["construction"]


@pytest.fixture
def desk(tmp_path: Path, sources: tuple[Path, Path]) -> Desk:
    return Desk(tmp_path, sources[0])


def _correct_value(desk: Desk) -> None:
    desk.answers.correct(desk.detail().stored.id, (CONTRACT_VALUE, 0), str(NEW_VALUE))


@pytest.mark.parametrize("version", [RULES_VERSION, RULES_VERSION + 1])
def test_answers_survive_a_new_index_run_and_newer_rules(desk: Desk, version: int) -> None:
    _correct_value(desk)
    record_id = desk.detail().stored.id
    desk.answers.confirm(record_id, (PARTY_NAME, 1))
    desk.answers.reject(record_id, (TITLE, 0))

    files_read = desk.index(version)

    assert files_read == (0 if version == RULES_VERSION else 1)  # newer rules read it again
    assert desk.contracts.list(ContractQuery()).items[0].summary.value == NEW_VALUE
    assert desk.state(CONTRACT_VALUE) is FieldState.CORRECTED
    assert desk.state(PARTY_NAME, 1) is FieldState.CONFIRMED
    assert desk.state(TITLE) is FieldState.REJECTED


def test_a_party_answer_never_lands_on_the_other_party(desk: Desk) -> None:
    desk.answers.correct(desk.detail().stored.id, (PARTY_NAME, 0), "Công ty TNHH Demo Tên Mới")
    before = desk.detail().stored.record

    desk.index(RULES_VERSION + 1, SwappedParties())

    after = desk.detail().stored.record
    first, second = before.get(PARTY_NAME, 0), after.get(PARTY_NAME, 1)
    assert first is not None and second is not None
    assert second.read.value == first.read.value  # the parties really changed places
    assert desk.state(PARTY_NAME, 0) is FieldState.READ
    assert desk.state(PARTY_NAME, 1) is FieldState.READ
    with pytest.raises(FieldAnswerError, match="nothing to undo"):
        desk.answers.undo(desk.detail().stored.id, (PARTY_NAME, 0))


def test_changed_content_asks_again(desk: Desk, sources: tuple[Path, Path]) -> None:
    _correct_value(desk)
    shutil.copyfile(sources[1], desk.file)

    desk.index()

    assert desk.state(CONTRACT_VALUE) is FieldState.READ
    assert desk.detail().row.summary.value != NEW_VALUE


def test_the_users_file_is_untouched(desk: Desk) -> None:
    before = (desk.file.read_bytes(), desk.file.stat().st_mtime_ns)
    record_id = desk.detail().stored.id
    _correct_value(desk)
    desk.answers.undo(record_id, (CONTRACT_VALUE, 0))
    desk.answers.confirm(record_id, (CONTRACT_VALUE, 0))
    desk.answers.reject(record_id, (CONTRACT_VALUE, 0))
    assert (desk.file.read_bytes(), desk.file.stat().st_mtime_ns) == before
    assert [item.name for item in desk.file.parent.iterdir()] == [desk.file.name]
