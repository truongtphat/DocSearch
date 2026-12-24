"""The field pass reads invoices without XML from their word boxes (M15-T27).

The index is a real migrated file; the originals are files of the test folder, so their size and
modification time are real. The previewer gives the words of each page and the OCR engine the
words of a scan. Linked PDFs are in ``test_field_pass_invoice_links.py``. Every name is invented.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.fields.base import RULES_VERSION
from docsearch.ocr.base import OcrError
from tests.unit.fields.contracts.support import sale_text
from tests.unit.services._field_seed import (
    add_real_file,
    read_note,
    record_count,
    record_hash,
    set_hash,
)
from tests.unit.services._invoice_pass_support import (
    ENGINE_FAILED,
    ScanEngine,
    Setup,
    _link,
    _other,
)


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    env = Setup(tmp_path)
    yield env
    env.close()


def test_a_text_and_a_scan_invoice_get_records_whose_fields_have_boxes(setup: Setup) -> None:
    text_id = setup.add_text_invoice("text.pdf")
    scan_id = setup.add_scan_invoice("scan.pdf")

    setup.run()

    text_record = setup.record(text_id)
    scan_record = setup.record(scan_id)
    assert text_record is not None
    assert scan_record is not None
    assert (text_record.doc_type, text_record.source) == (DocumentType.INVOICE, RecordSource.TEXT)
    assert (scan_record.doc_type, scan_record.source) == (DocumentType.INVOICE, RecordSource.SCAN)
    for record in (text_record, scan_record):
        assert record.fields
        assert all(field.read.box is not None for field in record.fields)
    assert setup.engine.calls == [1]


def test_words_are_asked_for_three_pages_of_a_ten_page_invoice(setup: Setup) -> None:
    setup.add_text_invoice("long.pdf", pages=10)

    setup.run()

    assert [number for _name, number in setup.previewer.rendered] == [1, 2, 10]


def test_no_words_are_asked_for_a_contract_or_an_unclaimed_file(setup: Setup) -> None:
    contract = setup.folder / "contract.pdf"
    contract.write_bytes(b"%synthetic contract")
    note = setup.folder / "note.pdf"
    note.write_bytes(b"%synthetic note")
    add_real_file(setup.conn, contract, [sale_text()])
    add_real_file(setup.conn, note, ["Ghi chu thong thuong, khong phai hoa don"])

    setup.run()

    assert setup.previewer.rendered == []


def test_no_transaction_is_open_while_words_are_read(setup: Setup) -> None:
    setup.add_text_invoice("text.pdf")
    seen: list[bool] = []

    def write_meanwhile() -> None:
        seen.append(any(conn.in_transaction for conn in setup.opened))
        other = _other(setup)
        try:
            other.execute("INSERT INTO roots (path) VALUES (?)", ("Meanwhile",))
        finally:
            other.close()

    setup.previewer.on_render = write_meanwhile
    setup.run()

    assert seen == [False]
    assert setup.record(1) is not None


def test_a_stop_while_words_are_read_leaves_the_file_for_the_next_run(setup: Setup) -> None:
    file_id = setup.add_scan_invoice("scan.pdf", pages=2)
    setup.previewer.on_render = lambda: setattr(setup, "stop", True)

    counts = setup.run()

    assert (counts.records, read_note(setup.conn, file_id)) == (0, None)
    assert record_count(setup.conn) == 0
    setup.previewer.on_render = None
    setup.stop = False
    assert setup.run().records == 1
    assert setup.engine.calls == [1, 1, 2]


def test_a_changed_file_gets_no_note_and_the_old_record_stays(setup: Setup) -> None:
    old_id = setup.add_text_invoice("old.pdf")
    setup.run()
    old_note = read_note(setup.conn, old_id)
    old_hash = record_hash(setup.conn, old_id)
    # The index learns of a new version whose stamp does not match the file on disk.
    setup.conn.execute(
        "UPDATE files SET hash = 'new-hash', mtime_ns = mtime_ns + 1 WHERE id = ?", (old_id,)
    )
    new_id = setup.add_text_invoice("fresh.pdf")

    counts = setup.run()

    assert (read_note(setup.conn, old_id), record_hash(setup.conn, old_id)) == (old_note, old_hash)
    assert record_hash(setup.conn, new_id) == "hash-fresh.pdf"
    assert (counts.read, counts.records) == (2, 1)


def test_a_hash_change_while_words_are_read_writes_nothing(setup: Setup) -> None:
    file_id = setup.add_text_invoice("text.pdf")
    done: list[bool] = []

    def change_hash_once() -> None:
        if done:
            return
        done.append(True)
        other = _other(setup)
        try:
            set_hash(other, file_id, "changed-hash")
        finally:
            other.close()

    setup.previewer.on_render = change_hash_once
    setup.run()

    assert (record_count(setup.conn), read_note(setup.conn, file_id)) == (0, None)


def test_a_pdf_linked_while_words_are_read_writes_nothing(setup: Setup) -> None:
    file_id = setup.add_text_invoice("text.pdf")
    done: list[bool] = []

    def link_once() -> None:
        if done:
            return
        done.append(True)
        other = _other(setup)
        try:
            _link(other, file_id, "linked-meanwhile.xml")
        finally:
            other.close()

    setup.previewer.on_render = link_once
    setup.run()

    assert (record_count(setup.conn), read_note(setup.conn, file_id)) == (0, None)


def test_a_failing_engine_gives_the_failed_note_and_no_path_in_the_log(
    setup: Setup, caplog: pytest.LogCaptureFixture
) -> None:
    file_id = setup.add_scan_invoice("scan.pdf")
    setup.engine = ScanEngine([], error=OcrError(ENGINE_FAILED))

    with caplog.at_level(logging.DEBUG):
        counts = setup.run()

    assert counts.failed == 1
    assert read_note(setup.conn, file_id) == ("failed", "ocr_error", RULES_VERSION)
    assert str(setup.folder) not in caplog.text
    assert ENGINE_FAILED not in caplog.text
