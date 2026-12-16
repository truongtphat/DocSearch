"""End-to-end integration tests for indexing and searching e-invoices (M13-T06)."""

from __future__ import annotations

import shutil
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.domain.search_spec import FilterSpec, SearchMode
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, PageRepository
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth
from docsearch_testkit.einvoice_xml import XmlLayout, build_xml_bytes
from tests.completeness_support import file_completeness


def _normalizer() -> Normalizer:
    return Normalizer(builtin_packs())


def _index(root: Path, db: Path) -> IndexingService:
    return IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db))


def _search(root: Path, db: Path) -> SearchService:
    return SearchService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db))


def _included_files(root: Path) -> tuple[str, ...]:
    return tuple(
        sorted(
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in (".pdf", ".xml")
        )
    )


@pytest.fixture(scope="module")
def indexed_set(tmp_path_factory: pytest.TempPathFactory) -> tuple[EInvoiceSet, Path]:
    base = tmp_path_factory.mktemp("einvoice_index")
    root = base / "docs"
    db = base / "index.db"
    dataset = generate_einvoices(root, seed=13)
    _index(root, db).run(RunKind.MANUAL)
    return dataset, db


def test_good_and_broken_invoices_match_truth_and_flags(
    indexed_set: tuple[EInvoiceSet, Path],
) -> None:
    dataset, db = indexed_set
    fold = _normalizer().normalize_for_search
    conn = open_migrated_index(db)
    try:
        files = FileRepository(conn)
        pages = PageRepository(conn)
        invoices = InvoiceRepository(conn, fold)
        checked = 0
        for item in dataset.files:
            if item.group not in ("good", "broken"):
                continue
            path = dataset.root / item.path
            record = files.get_by_path(path)
            assert record is not None and record.id is not None, item.path
            assert record.kind is FileKind.EINVOICE, item.path
            assert record.state is FileState.COMPLETE, item.path
            assert record.page_count == 1, item.path
            assert len(list(pages.iter_pages(record.id))) == 1, item.path
            stored = invoices.get_by_file(record.id)
            assert stored is not None, item.path
            truth = read_truth(path.with_name(f"{path.name}.truth.json"))
            assert truth.invoice is not None
            assert stored.invoice == truth.invoice, item.path
            assert tuple(flag.code for flag in stored.flags) == truth.expected_flags, item.path
            checked += 1
        assert checked == 22
    finally:
        conn.close()


def test_bad_files_and_other_xml_with_zero_silent_skips(
    indexed_set: tuple[EInvoiceSet, Path],
) -> None:
    dataset, db = indexed_set
    fold = _normalizer().normalize_for_search
    expected_reasons = {
        "xml_unsafe": FailureReason.XML_UNSAFE,
        "einvoice_invalid": FailureReason.EINVOICE_INVALID,
    }
    conn = open_migrated_index(db)
    try:
        files = FileRepository(conn)
        failures = FailureRepository(conn)
        invoices = InvoiceRepository(conn, fold)
        for item in dataset.files:
            if item.group != "bad":
                continue
            path = dataset.root / item.path
            record = files.get_by_path(path)
            assert record is not None and record.id is not None, item.path
            if item.expected == "not_invoice":
                assert record.kind is FileKind.OTHER_XML, item.path
                assert record.state is FileState.COMPLETE, item.path
                assert record.page_count == 0, item.path
                assert failures.get(path) is None, item.path
                assert invoices.get_by_file(record.id) is None, item.path
            else:
                failure = failures.get(path)
                assert failure is not None, item.path
                assert failure.reason is expected_reasons[item.expected], item.path
                assert record.state is FileState.FAILED, item.path
                assert invoices.get_by_file(record.id) is None, item.path
    finally:
        conn.close()

    completeness = file_completeness(dataset.root, db, _included_files(dataset.root))
    assert completeness.silent_skips == ()
    assert completeness.indexed + completeness.failed == completeness.total


def test_einvoices_searchable_by_number_unaccented_seller_and_tax_code(
    indexed_set: tuple[EInvoiceSet, Path],
) -> None:
    dataset, db = indexed_set
    path = dataset.root / "good" / "good_01_single_rate.xml"
    invoice = read_truth(path.with_name(f"{path.name}.truth.json")).invoice
    assert invoice is not None
    assert invoice.seller.tax_code is not None
    service = _search(dataset.root, db)
    filters = FilterSpec(kinds=frozenset({FileKind.EINVOICE}))
    unaccented_seller = _normalizer().normalize_for_search(invoice.seller.name)

    for query in (invoice.number, unaccented_seller, invoice.seller.tax_code):
        result = service.search(query, mode=SearchMode.NORMAL, filters=filters)
        hit_paths = {hit.file_path for hit in result.hits}
        assert path in hit_paths, query
        assert all(hit.kind is FileKind.EINVOICE for hit in result.hits)


def test_second_run_on_unchanged_set_reads_nothing_new(tmp_path: Path) -> None:
    root = tmp_path / "docs"
    db = tmp_path / "index.db"
    generate_einvoices(root, seed=13)
    service = _index(root, db)

    first = service.run(RunKind.MANUAL)
    second = service.run(RunKind.MANUAL)

    assert first.new > 0
    assert (
        second.new,
        second.changed,
        second.touched,
        second.deleted,
        second.moved,
        second.failed,
    ) == (0, 0, 0, 0, 0, 0)


def _stored_invoice(db: Path, path: Path) -> Decimal | None:
    fold = _normalizer().normalize_for_search
    conn = open_migrated_index(db)
    try:
        record = FileRepository(conn).get_by_path(path)
        if record is None or record.id is None:
            return None
        stored = InvoiceRepository(conn, fold).get_by_file(record.id)
        return None if stored is None else stored.invoice.total
    finally:
        conn.close()


def _invoice_count(db: Path) -> int:
    fold = _normalizer().normalize_for_search
    conn = open_migrated_index(db)
    try:
        return InvoiceRepository(conn, fold).count()
    finally:
        conn.close()


def test_edit_move_and_delete_einvoice_updates_invoice_tables(tmp_path: Path) -> None:
    root = tmp_path / "docs"
    db = tmp_path / "index.db"
    generate_einvoices(root, seed=13)
    single_root = tmp_path / "single"
    single_root.mkdir()
    src_xml = root / "good" / "good_01_single_rate.xml"
    truth = read_truth(src_xml.with_name(f"{src_xml.name}.truth.json")).invoice
    assert truth is not None
    xml_path = single_root / "invoice_01.xml"
    shutil.copy2(src_xml, xml_path)

    service = _index(single_root, db)
    initial = service.run(RunKind.MANUAL)
    assert (initial.new, initial.failed) == (1, 0)

    new_total = truth.total + Decimal(1000)
    xml_path.write_bytes(build_xml_bytes(replace(truth, total=new_total), XmlLayout()))
    changed = service.run(RunKind.MANUAL)
    assert (changed.changed, changed.failed) == (1, 0)
    assert _stored_invoice(db, xml_path) == new_total

    moved_path = single_root / "sub" / "invoice_moved.xml"
    moved_path.parent.mkdir()
    shutil.move(str(xml_path), str(moved_path))
    moved = service.run(RunKind.MANUAL)
    assert (moved.moved, moved.new, moved.failed) == (1, 0, 0)
    assert _stored_invoice(db, xml_path) is None
    assert _stored_invoice(db, moved_path) == new_total
    assert _invoice_count(db) == 1

    moved_path.unlink()
    deleted = service.run(RunKind.MANUAL)
    assert (deleted.deleted, deleted.failed) == (1, 0)
    assert _stored_invoice(db, moved_path) is None
    assert _invoice_count(db) == 0
