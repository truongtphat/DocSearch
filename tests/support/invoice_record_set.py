"""A small synthetic set of invoices read from PDFs and scans, for the invoice list tests (M15-T14).

Three families of the tuning split give one text PDF each, and a fourth family gives one scan. The
documents (not their sidecars) are copied into the indexed folder and indexed. The scan is read by
the real OCR pass (Tesseract: the caller skips without it), then every record is read by the field
pass. Then an XML invoice with the values of the first PDF is added, which hides that PDF, and the
second PDF is copied into another folder: a group of two copies. Every expected value comes from the
sidecar truth files, never from the code under test. Nothing here is a fixture: tests wrap it.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import DocumentType, FieldValue, RecordSource
from docsearch.domain.document_lists import (
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    TOTAL,
)
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_answers import FieldAnswerService
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from docsearch_testkit.invoice_gen import NOT_COUNTED, generate_invoices
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock
from tests.integration.pass_two_support import index_once, ocr_pass_with, settings_for
from tests.support.field_pass_real import one_worker, real_field_pass
from tests.unit.index.invoice_list_support import xml_invoice

SEED: Final = 14
TEXT_FAMILIES: Final = 3
XML_NAME: Final = "linked.xml"


@dataclass(frozen=True, slots=True)
class RecordSet:
    """The indexed set: where it is, which documents it holds and their truth.

    Attributes:
        db: The index file (its folder is the app-data folder of the CLI tests).
        root: The indexed folder.
        texts: The three text PDFs; the first one is hidden behind the XML invoice.
        scan: The scan, of a family that has no text PDF in the set.
        copy: A copy of ``texts[1]`` in another folder of the indexed tree.
        truths: The sidecar truth of every document, by file name (a copy shares its name).
    """

    db: Path
    root: Path
    texts: tuple[Path, ...]
    scan: Path
    copy: Path
    truths: dict[str, FieldTruth]

    def truth_of(self, path: Path) -> FieldTruth:
        """The sidecar truth of a document of the set, by its file name."""
        return self.truths[path.name]


def truth_value(truth: FieldTruth, name: str) -> FieldValue | None:
    """The truth value of the first field called ``name``; None when the text has none."""
    found = [item for item in truth.fields if item.name == name]
    return found[0].value if found else None


def text_of(truth: FieldTruth, name: str) -> str:
    value = truth_value(truth, name)
    assert isinstance(value, str), f"{name} is not text in the truth"
    return value


def amount_of(truth: FieldTruth, name: str) -> Decimal:
    value = truth_value(truth, name)
    assert isinstance(value, Decimal), f"{name} is not an amount in the truth"
    return value


def day_of(truth: FieldTruth, name: str) -> date:
    value = truth_value(truth, name)
    assert isinstance(value, date), f"{name} is not a date in the truth"
    return value


def build_record_set(work: Path) -> RecordSet:
    """Generate, copy, index and read the set under ``work``; returns what it holds."""
    generated = work / "generated"
    root = work / "real"
    db = work / "index.db"
    generate_invoices(
        generated, seed=SEED, per_family=1, scans_per_family=1, splits=(Split.TUNING,)
    )
    docs = _tuning_invoices(generated)
    text_families = sorted({t.family for _p, t in docs if t.source is RecordSource.TEXT})
    scan_families = sorted({t.family for _p, t in docs if t.source is RecordSource.SCAN})
    scan_family = scan_families[TEXT_FAMILIES]
    texts_src = [_pick(docs, fam, RecordSource.TEXT) for fam in text_families[:TEXT_FAMILIES]]
    scan_src = _pick(docs, scan_family, RecordSource.SCAN)
    texts = [_copy_into(path, root) for path, _truth in texts_src]
    scan = _copy_into(scan_src[0], root / "scans")
    copy = _copy_into(texts_src[1][0], root / "copies")
    truths = {path.name: truth for path, truth in (*texts_src, scan_src)}
    settings = settings_for(root)
    index_once(db, settings)
    ocr_pass_with(db, settings, FakeClock(T0), one_worker(db)).run()
    real_field_pass(db).run()
    _confirm_tax(db, (texts[1], texts[2], copy))
    _add_xml(db, texts_src[0][1])
    return RecordSet(db=db, root=root, texts=tuple(texts), scan=scan, copy=copy, truths=truths)


def _tuning_invoices(folder: Path) -> list[tuple[Path, FieldTruth]]:
    """The tuning invoices of the generated folder with their truth, minus the not-counted ones."""
    return [
        (path, truth)
        for path, truth in iter_fields(folder / Split.TUNING.value)
        if truth.doc_type is DocumentType.INVOICE and truth.family not in NOT_COUNTED
    ]


def _pick(
    docs: list[tuple[Path, FieldTruth]], family: str, source: RecordSource
) -> tuple[Path, FieldTruth]:
    """The first document of ``family`` read from ``source``."""
    for path, truth in docs:
        if truth.family == family and truth.source is source:
            return path, truth
    raise AssertionError(f"no {source.value} document of family {family}")


def _copy_into(path: Path, folder: Path) -> Path:
    """Copy one document (not its sidecar) into ``folder``; returns the copy's path."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / path.name
    shutil.copy(path, target)
    return target


def _confirm_tax(db: Path, paths: tuple[Path, ...]) -> None:
    """The user confirms the seller tax code of each record: the synthetic codes fail the checksum,
    so the reader leaves them to check, and a record is settled only when its code is."""
    service = FieldAnswerService(
        lambda: open_migrated_index(db), index_exists=db.exists, now=lambda: T0
    )
    for path in paths:
        conn = open_migrated_index(db)
        try:
            file = FileRepository(conn).get_by_path(path)
            assert file is not None and file.id is not None, f"{path.name} is not indexed"
            stored = UnitOfWork(conn).fields.get_by_file(file.id)
            assert stored is not None, f"{path.name} has no record"
            record_id = stored.id
        finally:
            conn.close()
        service.confirm(record_id, (SELLER_TAX_CODE, 0))


def _add_xml(db: Path, truth: FieldTruth) -> None:
    """An XML invoice with the values of ``truth``: it hides the PDF of the same invoice."""
    conn = open_migrated_index(db)
    try:
        xml_invoice(
            conn,
            XML_NAME,
            serial=text_of(truth, INVOICE_SERIAL),
            number=text_of(truth, INVOICE_NUMBER),
            seller=text_of(truth, SELLER_NAME),
            seller_tax=text_of(truth, SELLER_TAX_CODE),
            total=str(amount_of(truth, TOTAL)),
            day=day_of(truth, ISSUE_DATE),
        )
    finally:
        conn.close()
