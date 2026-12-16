"""XML and e-invoice sniffing tests (M13-T06).

Verifies that ``sniff`` detects e-invoices across UTF-8, UTF-16, BOMs, namespaces and
envelopes, classifies other XML as ``FileKind.OTHER_XML``, treats non-XML ``.xml`` files as
``FAKE_EXTENSION``, and preserves PDF/office reclassification.
"""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind
from docsearch.scanning.sniff import SniffResult, kind_from_extension, sniff
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices

PDF_BODY = b"%PDF-1.7\n1 0 obj\n<< >>\nendobj\n%%EOF\n"
CATALOG_XML = b'<?xml version="1.0" encoding="UTF-8"?>\n<Catalog><Item/></Catalog>\n'


@pytest.fixture(scope="module")
def einvoice_set(tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    return generate_einvoices(tmp_path_factory.mktemp("sniff_xml_set"), seed=13)


def test_xml_extension_maps_to_other_xml() -> None:
    assert kind_from_extension("invoice.xml") is FileKind.OTHER_XML
    assert kind_from_extension("INVOICE.XML") is FileKind.OTHER_XML


def test_every_good_and_broken_synthetic_file_sniffs_as_einvoice(
    einvoice_set: EInvoiceSet,
) -> None:
    checked = 0
    for item in einvoice_set.files:
        if item.group not in ("good", "broken"):
            continue
        result = sniff(einvoice_set.root / item.path)
        assert result == SniffResult(FileKind.EINVOICE, failure=None, reclassified=False), item.path
        checked += 1
    assert checked == 22


def test_catalog_xml_sniffs_as_other_xml(einvoice_set: EInvoiceSet, tmp_path: Path) -> None:
    bad_not_invoice = einvoice_set.root / "bad" / "bad_08_not_invoice.xml"
    standalone = tmp_path / "catalog.xml"
    standalone.write_bytes(CATALOG_XML)

    assert sniff(bad_not_invoice) == SniffResult(FileKind.OTHER_XML)
    assert sniff(standalone) == SniffResult(FileKind.OTHER_XML)


@pytest.mark.parametrize(
    ("bom", "encoding"),
    [
        (codecs.BOM_UTF8, "utf-8"),
        (codecs.BOM_UTF16_LE, "utf-16-le"),
        (codecs.BOM_UTF16_BE, "utf-16-be"),
    ],
)
def test_bom_and_utf16_einvoice_variants(
    einvoice_set: EInvoiceSet, tmp_path: Path, bom: bytes, encoding: str
) -> None:
    source = (einvoice_set.root / "good" / "good_01_single_rate.xml").read_text(encoding="utf-8")
    target = tmp_path / f"bom_{encoding}.xml"
    target.write_bytes(bom + source.encode(encoding))

    assert sniff(target) == SniffResult(FileKind.EINVOICE)


def test_einvoice_behind_long_header_within_8kb_head(tmp_path: Path) -> None:
    padding = b"<!-- " + b"a" * 3000 + b" -->\n"
    payload = (
        b'<?xml version="1.0" encoding="UTF-8"?>\n'
        + padding
        + b"<HDon><DLHDon><TTChung><SHDon>0000001</SHDon></TTChung></DLHDon></HDon>\n"
    )
    path = tmp_path / "padded.xml"
    path.write_bytes(payload)

    assert sniff(path) == SniffResult(FileKind.EINVOICE)


def test_namespaced_and_whitespace_prefixed_einvoice(tmp_path: Path) -> None:
    path = tmp_path / "ns.xml"
    path.write_bytes(
        b"  \n\t<inv:HDon xmlns:inv='http://example.invalid/inv'><inv:DLHDon/></inv:HDon>\n"
    )

    assert sniff(path) == SniffResult(FileKind.EINVOICE)


def test_pdf_renamed_to_xml_is_reclassified_to_pdf(tmp_path: Path) -> None:
    path = tmp_path / "disguised.xml"
    path.write_bytes(PDF_BODY)

    assert sniff(path) == SniffResult(FileKind.PDF, failure=None, reclassified=True)


def test_einvoice_renamed_to_pdf_is_reclassified(einvoice_set: EInvoiceSet, tmp_path: Path) -> None:
    raw = (einvoice_set.root / "good" / "good_01_single_rate.xml").read_bytes()
    path = tmp_path / "actually_einvoice.pdf"
    path.write_bytes(raw)

    assert sniff(path) == SniffResult(FileKind.EINVOICE, failure=None, reclassified=True)


def test_random_text_named_xml_fails_with_fake_extension(tmp_path: Path) -> None:
    path = tmp_path / "notes.xml"
    path.write_bytes(b"plain text without any xml tag\n")

    assert sniff(path) == SniffResult(FileKind.UNKNOWN, FailureReason.FAKE_EXTENSION)


def test_other_xml_named_pdf_fails_with_fake_extension(tmp_path: Path) -> None:
    path = tmp_path / "catalog.pdf"
    path.write_bytes(CATALOG_XML)

    assert sniff(path) == SniffResult(FileKind.UNKNOWN, FailureReason.FAKE_EXTENSION)
