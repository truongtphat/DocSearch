"""Both readers in one registry: each tuning document is claimed by its own type only (M15-T13).

The contract and invoice sets are generated (tuning split only, text layers, no scans) in a
temporary folder. Every document is read through the registry without word boxes: the claim
alone decides the type. A look-alike (a document of neither type) must be claimed by no reader.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.domain.document_fields import RecordSource
from docsearch.extractors.docx import DocxExtractor
from docsearch.extractors.pdf import PdfExtractor
from docsearch.fields.base import DocumentReaderRegistry, DocumentText, PageText
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices import InvoiceReader
from docsearch.text.normalize import to_nfc
from docsearch_testkit.contract_gen import NOT_LEARNED_YET, generate_contracts
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from docsearch_testkit.invoice_gen import NOT_COUNTED, generate_invoices

SEED = 23
TUNING = Split.TUNING.value


def _text_document(path: Path, source: RecordSource) -> DocumentText:
    extractor = DocxExtractor() if path.suffix == ".docx" else PdfExtractor()
    pages = tuple(
        PageText(number=page.number, text=to_nfc(page.text or ""))
        for page in extractor.iter_pages(path)
    )
    return DocumentText(source=source, pages=pages)


def _tuning_truths(root: Path) -> list[tuple[Path, FieldTruth]]:
    return [
        (path, truth)
        for path, truth in iter_fields(root / TUNING)
        if truth.source is not RecordSource.SCAN
        and truth.family not in (*NOT_COUNTED, *NOT_LEARNED_YET)
    ]


def test_each_tuning_document_is_claimed_by_its_own_reader_only(tmp_path: Path) -> None:
    invoices = tmp_path / "invoices"
    contracts = tmp_path / "contracts"
    generate_invoices(invoices, seed=SEED, per_family=1, scans_per_family=0, splits=(Split.TUNING,))
    generate_contracts(
        contracts, seed=SEED, per_family=1, scans_per_family=0, splits=(Split.TUNING,)
    )
    registry = DocumentReaderRegistry((ContractReader(), InvoiceReader()))
    seen: dict[str, int] = {"invoice": 0, "contract": 0, "none": 0}
    for root in (invoices, contracts):
        for path, truth in _tuning_truths(root):
            doc = _text_document(path, truth.source)
            record = registry.read_document(doc)
            if truth.doc_type is None:
                assert record is None, path.name
                seen["none"] += 1
                continue
            assert record is not None, path.name
            assert record.doc_type is truth.doc_type, path.name
            seen[truth.doc_type.value] += 1
    assert seen["invoice"] > 0 and seen["contract"] > 0 and seen["none"] > 0, seen
