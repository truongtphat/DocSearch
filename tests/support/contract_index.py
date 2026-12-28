"""Index of the synthetic contract set for the contract service, export and CLI tests (M15-T09).

The tuning families of the set (T02, one document per family and text kind, no scans) are written
under a folder, indexed, and read by the field pass (M15-T08). The held-out and gate families are
not written at all. Every expected value comes from the sidecar truth files, never from the code
under test. Nothing here is a fixture: each test module wraps these helpers in its own fixtures.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldState,
    FieldValue,
    RecordSource,
)
from docsearch.domain.enums import FileKind, FileState, RunKind
from docsearch.domain.models import FileRecord
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_pass import FieldPass
from docsearch.services.indexing import IndexingService
from docsearch_testkit.contract_gen import NOT_LEARNED_YET, generate_contracts
from docsearch_testkit.field_truth import FieldTruth, Split, TruthField, fields_path, iter_fields
from tests.support.invoice_index import Connect

PER_FAMILY = 1
INVOICE_LIKE_HASH = "hash-invoice-like-record"
ANSWER_TIME = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class KnownContract:
    """One contract of the set: its record id, its file and what the truth file says.

    Attributes:
        record_id: Id of the stored record (the contract's file has exactly one).
        path: Path of the contract's file.
        truth: The sidecar truth of the file.
    """

    record_id: int
    path: Path
    truth: FieldTruth

    def fields_named(self, name: str) -> tuple[TruthField, ...]:
        """Every truth field called ``name``, in index order."""
        found = [item for item in self.truth.fields if item.name == name]
        return tuple(sorted(found, key=lambda item: item.index))

    def value(self, name: str) -> FieldValue | None:
        """The truth value of the first field called ``name``; None when the text has none."""
        found = self.fields_named(name)
        return found[0].value if found else None

    @property
    def signing_date(self) -> date | None:
        """The truth signing date."""
        value = self.value("signing_date")
        return value if isinstance(value, date) else None

    @property
    def end_date(self) -> date | None:
        """The truth end date."""
        value = self.value("end_date")
        return value if isinstance(value, date) else None

    @property
    def amount(self) -> Decimal | None:
        """The truth contract value, an exact amount; None when the text has none."""
        value = self.value("contract_value")
        return value if isinstance(value, Decimal) else None

    @property
    def currency(self) -> str | None:
        """The truth currency code, upper case; None when the text has none."""
        value = self.value("currency")
        return value.upper() if isinstance(value, str) else None

    @property
    def parties(self) -> tuple[str, ...]:
        """The truth party names in index order."""
        return tuple(str(item.value) for item in self.fields_named("party_name"))

    @property
    def tax_codes(self) -> tuple[str, ...]:
        """The truth party tax codes in index order, as written (a party may have none)."""
        return tuple(str(item.value) for item in self.fields_named("party_tax_code"))

    @property
    def party_pairs(self) -> tuple[tuple[str, str | None], ...]:
        """(party name, tax code or None) per party index, in index order."""
        names = {item.index: str(item.value) for item in self.fields_named("party_name")}
        taxes = {item.index: str(item.value) for item in self.fields_named("party_tax_code")}
        return tuple((names[index], taxes.get(index)) for index in sorted(names))

    @property
    def appendix_of(self) -> str | None:
        """The truth appendix number, or None for a contract that is not an appendix."""
        value = self.value("appendix_of")
        return value if isinstance(value, str) else None


def _record_id(connect: Connect, path: Path) -> int:
    conn = connect()
    try:
        uow = UnitOfWork(conn)
        file = uow.files.get_by_path(path)
        assert file is not None and file.id is not None, path.name
        stored = uow.fields.get_by_file(file.id)
        assert stored is not None, f"no record for {path.name}"
        return stored.id
    finally:
        conn.close()


def _known(docs: Path, connect: Connect) -> tuple[KnownContract, ...]:
    contracts: list[KnownContract] = []
    for path, truth in iter_fields(docs / Split.TUNING.value):
        if truth.doc_type is DocumentType.CONTRACT:
            contracts.append(KnownContract(_record_id(connect, path), path, truth))
    return tuple(sorted(contracts, key=lambda item: item.record_id))


def _write_learned_contracts(docs: Path) -> None:
    """The tuning set in ``docs``, without the families the reader has not learned yet."""
    written = generate_contracts(
        docs, per_family=PER_FAMILY, scans_per_family=0, splits=(Split.TUNING,)
    )
    for item in written.files:
        if item.family in NOT_LEARNED_YET:
            path = docs / item.path
            fields_path(path).unlink()
            path.unlink()


def index_contracts(docs: Path, connect: Connect) -> tuple[KnownContract, ...]:
    """Write the tuning families under ``docs``, index them and run the field pass on them.

    Returns the contracts of the set (look-alikes are not contracts and are left out).
    """
    _write_learned_contracts(docs)
    IndexingService(Settings(roots=(docs / Split.TUNING.value,)), connect=connect).run(
        RunKind.MANUAL
    )
    FieldPass(connect, DocumentReaderRegistry((ContractReader(),))).run()
    return _known(docs, connect)


def add_invoice_type_record(connect: Connect, folder: Path) -> int:
    """Store a record of the invoice type for a file that is not a contract; returns its id."""
    conn = connect()
    try:
        with UnitOfWork(conn) as uow:
            root_id = uow.files.ensure_root(folder)
            path = folder / "invoice_like.pdf"
            file = uow.files.add(
                root_id,
                FileRecord(
                    path=path,
                    size=1,
                    mtime_ns=1,
                    kind=FileKind.PDF,
                    state=FileState.COMPLETE,
                    hash=INVOICE_LIKE_HASH,
                ),
            )
            assert file.id is not None
            uow.fields.replace_for_file(
                file.id,
                INVOICE_LIKE_HASH,
                DocumentRecord(
                    doc_type=DocumentType.INVOICE,
                    source=RecordSource.TEXT,
                    rules_version=1,
                    fields=(),
                ),
            )
            stored = uow.fields.get_by_file(file.id)
            assert stored is not None
            return stored.id
    finally:
        conn.close()


def answer_field(
    connect: Connect,
    contract: KnownContract,
    name: str,
    index: int,
    *,
    state: FieldState,
    value: FieldValue | None = None,
) -> None:
    """Store a person's answer to one field of ``contract`` and refresh its list columns."""
    conn = connect()
    try:
        with UnitOfWork(conn) as uow:
            file = uow.files.get_by_path(contract.path)
            assert file is not None and file.hash is not None
            stored = uow.fields.get(contract.record_id)
            assert stored is not None
            field = stored.record.get(name, index)
            assert field is not None, f"{name} {index} is not in the record"
            answer = FieldAnswer(state, ANSWER_TIME, value)
            uow.field_answers.put(
                file.hash, DocumentType.CONTRACT, (name, index), field.read.value, answer
            )
            uow.fields.refresh(file.hash)
    finally:
        conn.close()


def stored_settled_totals(connect: Connect) -> dict[str, tuple[int, Decimal, int]]:
    """Per currency: (contracts with a settled value, their exact sum, contracts waiting).

    A group of copies counts once: its distinct settled values are summed; a group with no
    settled value waits once per currency. Groups are the stored copy keys (or content hashes
    without one). Computed in the test from the raw rows, not by the repository's totals code.
    """
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT currency, value_settled, value, COALESCE(copy_key, 'hash:' || content_hash) "
            "FROM document_records WHERE doc_type = 'contract' AND currency IS NOT NULL "
            "AND value IS NOT NULL"
        ).fetchall()
    finally:
        conn.close()
    groups: dict[str, list[tuple[str, bool, Decimal]]] = {}
    for currency, settled, value, group in rows:
        groups.setdefault(str(group), []).append(
            (str(currency), int(settled) == 1, Decimal(str(value)))
        )
    result: dict[str, tuple[int, Decimal, int]] = {}
    for members in groups.values():
        settled_values = {(cur, value) for cur, flag, value in members if flag}
        for cur, value in settled_values:
            count, total, waiting = result.get(cur, (0, Decimal(0), 0))
            result[cur] = (count + 1, total + value, waiting)
        if not settled_values:
            for cur in {cur for cur, _, _ in members}:
                count, total, waiting = result.get(cur, (0, Decimal(0), 0))
                result[cur] = (count, total, waiting + 1)
    return result


def plain_form(text: str) -> str:
    """Search form for the expectations: no accents, no case, đ as d."""
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold().replace("\u0111", "d")


def truth_copy_key(item: KnownContract) -> tuple[object, ...] | None:
    """The four values two copies share, from the sidecar truth; None when one is missing.

    The number is folded with no white space; the parties are a set of folded names (at least
    two); the value is in minor units; the currency is upper case. Tax codes and dates are not
    part of it (D-117).
    """
    number = item.value("contract_number")
    amount = item.amount
    currency = item.currency
    names = frozenset(plain_form(name) for name in item.parties)
    if not isinstance(number, str) or amount is None or currency is None or len(names) < 2:
        return None
    key_number = "".join(plain_form(number).split())
    return (key_number, names, int(amount * 100), currency)


def truth_copy_groups(known: Iterable[KnownContract]) -> tuple[tuple[KnownContract, ...], ...]:
    """The contracts grouped as copies, from the truth: one group per key, else one per file."""
    groups: dict[object, list[KnownContract]] = {}
    for item in known:
        key = truth_copy_key(item)
        groups.setdefault(key if key is not None else ("file", item.record_id), []).append(item)
    return tuple(tuple(members) for members in groups.values())


def truth_copy_counts(known: Iterable[KnownContract]) -> dict[int, int]:
    """Per contract record: how many other files hold a copy of it, from the truth grouping."""
    counts: dict[int, int] = {}
    for group in truth_copy_groups(known):
        for item in group:
            counts[item.record_id] = len(group) - 1
    return counts


def settled_record_ids(connect: Connect) -> frozenset[int]:
    """Ids of the contract records whose value is settled, as stored (raw rows)."""
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id FROM document_records WHERE doc_type = 'contract' AND value_settled = 1"
        ).fetchall()
    finally:
        conn.close()
    return frozenset(int(str(row[0])) for row in rows)


def check_level_record_ids(connect: Connect) -> frozenset[int]:
    """Ids of the contract records with a field read at level ``check`` (no answers are used)."""
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT DISTINCT r.id FROM document_records r "
            "JOIN document_fields f ON f.record_id = r.id "
            "WHERE r.doc_type = 'contract' AND f.level = 'check'"
        ).fetchall()
    finally:
        conn.close()
    return frozenset(int(str(row[0])) for row in rows)
