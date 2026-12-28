"""An index of version 13 learns its contract copies after the upgrade (M15-T22, D-117).

A fictional contract as Word and PDF file is indexed and read for real. The index is then put
back to version 13, upgraded, and read again by the real field pass.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.contract_query import ContractQuery, ContractRow
from docsearch.domain.document_fields import FieldState
from docsearch.domain.document_lists import CONTRACT_VALUE
from docsearch.domain.enums import RunKind
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.index.db import connect
from docsearch.services.contracts import ContractService
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.field_pass import FieldPass
from docsearch.services.indexing import IndexingService
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import Split
from tests.support.invoice_index import Connect, migrated_connector

FAMILY = "sale"
NEW_VALUE = Decimal("123456789")


def _index(folder: Path, connector: Connect) -> None:
    IndexingService(Settings(roots=(folder,)), connect=connector).run(RunKind.MANUAL)


def _read(connector: Connect) -> int:
    return FieldPass(connector, DocumentReaderRegistry((ContractReader(),))).run().read


def _undo_version_15(conn: sqlite3.Connection) -> None:
    """Remove what migration 0015 added: the side table, its indexes and the two key columns."""
    conn.execute("DROP TABLE invoice_records")
    conn.execute("DROP INDEX invoices_serial_number")
    conn.execute("DROP INDEX invoices_seller_key")
    conn.execute("ALTER TABLE invoices DROP COLUMN serial_key")
    conn.execute("ALTER TABLE invoices DROP COLUMN number_key")


def _undo_version_16(conn: sqlite3.Connection) -> None:
    """Remove what migration 0016 added: the record flag table."""
    conn.execute("DROP TABLE invoice_record_flags")


def _undo_version_17(conn: sqlite3.Connection) -> None:
    """Remove what migration 0017 added: the check index."""
    conn.execute("DROP INDEX document_records_check")


def _back_to_version_13(db: Path) -> None:
    conn = connect(db)
    try:
        conn.execute("DROP INDEX document_records_copy")
        conn.execute("ALTER TABLE document_records DROP COLUMN copy_key")
        _undo_version_17(conn)
        _undo_version_16(conn)
        _undo_version_15(conn)
        conn.execute("PRAGMA user_version = 13")
        conn.commit()
    finally:
        conn.close()


def _rows(contracts: ContractService) -> tuple[ContractRow, ...]:
    return contracts.list(ContractQuery()).items


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """One contract of the family as a Word and a PDF file."""
    made = generate_contracts(
        tmp_path / "made", per_family=1, scans_per_family=0, splits=(Split.TUNING,)
    )
    target = tmp_path / "docs"
    target.mkdir()
    for item in made.files:
        if item.family == FAMILY:
            shutil.copy(tmp_path / "made" / item.path, target)
    assert {path.suffix for path in target.iterdir()} >= {".docx", ".pdf"}
    return target


def test_the_field_pass_after_the_upgrade_finds_the_copies(tmp_path: Path, folder: Path) -> None:
    db = tmp_path / "index.db"
    connector = migrated_connector(db)
    contracts = ContractService(connector, index_exists=lambda: True)
    answers = FieldAnswerService(
        connector, index_exists=lambda: True, now=lambda: datetime(2026, 12, 24, tzinfo=UTC)
    )
    _index(folder, connector)
    files = _read(connector)
    for row in _rows(contracts):
        answers.correct(row.summary.id, (CONTRACT_VALUE, 0), str(NEW_VALUE))
    before = contracts.totals(ContractQuery())
    _back_to_version_13(db)

    assert [row.summary.copies for row in _rows(contracts)] == [0, 0]  # upgraded, not read yet
    assert _read(connector) == files

    assert [row.summary.copies for row in _rows(contracts)] == [1, 1]
    assert contracts.totals(ContractQuery()) == before
    assert [(line.count, line.total) for line in before] == [(1, NEW_VALUE)]
    for row in _rows(contracts):
        detail = contracts.show(row.summary.id)
        assert detail is not None
        value = detail.stored.record.get(CONTRACT_VALUE)
        assert value is not None and value.state is FieldState.CORRECTED
