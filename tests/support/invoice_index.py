"""Index of the synthetic e-invoice set, shared by the invoice service and CLI tests (M13-T09).

The set (T02) is written under a folder, indexed through a connection the caller chooses, and read
back with its truth sidecars. The truth is read from the sidecar files, never from the code under
test. Nothing here is a fixture: each test module wraps these helpers in its own fixtures.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.invoice import EInvoice
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.indexing import IndexingService
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth

GENERATION_SEED = 13
Connect = Callable[[], IndexConnection]


@dataclass(frozen=True, slots=True)
class Truth:
    """One good or broken invoice: its stored id, its file and what the truth file says."""

    invoice_id: int
    path: Path
    invoice: EInvoice
    flags: tuple[str, ...]
    group: str


def migrated_connector(db: Path) -> Connect:
    """A connection factory for the index file ``db`` (created and migrated when needed)."""
    return lambda: open_migrated_index(db)


def index_dataset(root: Path, connect: Connect) -> EInvoiceSet:
    """Write the synthetic set under ``root`` and index it through ``connect``."""
    dataset = generate_einvoices(root, seed=GENERATION_SEED)
    IndexingService(Settings(roots=(root,)), connect=connect).run(RunKind.MANUAL)
    return dataset


def stored_id(connect: Connect, path: Path) -> int:
    """The invoice id stored for the XML file ``path``."""
    conn = connect()
    try:
        uow = UnitOfWork(conn)
        record = uow.files.get_by_path(path)
        assert record is not None and record.id is not None, path.name
        stored = uow.invoices.get_by_file(record.id)
        assert stored is not None, path.name
        return stored.id
    finally:
        conn.close()


def load_truth(dataset: EInvoiceSet, connect: Connect) -> tuple[Truth, ...]:
    """The good and broken invoices of the set with their stored ids and truth."""
    items: list[Truth] = []
    for item in dataset.files:
        if item.group not in ("good", "broken"):
            continue
        path = dataset.root / item.path
        entry = read_truth(path.with_name(f"{path.name}.truth.json"))
        if entry.invoice is None:
            raise AssertionError(f"no invoice in the truth of {item.path}")
        items.append(
            Truth(
                invoice_id=stored_id(connect, path),
                path=path,
                invoice=entry.invoice,
                flags=entry.expected_flags,
                group=item.group,
            )
        )
    assert len({item.invoice_id for item in items}) == len(items), "one invoice per file"
    return tuple(items)
