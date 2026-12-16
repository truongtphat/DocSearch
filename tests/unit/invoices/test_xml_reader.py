"""The e-invoice XML reader maps each file as written (M13-T03).

The synthetic set of M13-T02 is generated once per module. Good and broken invoices must equal
their truth (full dataclass equality); hostile and bad files must give their expected outcome.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.common.errors import EInvoiceInvalidError, XmlUnsafeError
from docsearch.domain.enums import FailureReason
from docsearch.domain.invoice import EInvoice, InvoiceKind
from docsearch.invoices.xml_reader import (
    ReadOutcome,
    ReadResult,
    is_einvoice_root,
    read_einvoice,
    read_einvoice_bytes,
)
from docsearch.services.failures import failure_reason_for
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth
from docsearch_testkit.einvoice_xml import XmlLayout, build_xml_bytes

CODE_RE: Final = re.compile(r"^[a-z_]+(:[A-Za-z]+)?$")
SNIFF_BYTES: Final = 4096
EXPECTED_ERRORS: Final = {"xml_unsafe": XmlUnsafeError, "einvoice_invalid": EInvoiceInvalidError}


@pytest.fixture(scope="module")
def einvoice_set(tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    return generate_einvoices(tmp_path_factory.mktemp("einvoice_set"), seed=13)


@pytest.fixture(scope="module")
def good_invoice(einvoice_set: EInvoiceSet) -> EInvoice:
    path = einvoice_set.root / "good" / "good_01_single_rate.xml"
    invoice = read_truth(path.with_name(path.name + ".truth.json")).invoice
    assert invoice is not None
    return invoice


def _truth_of(root: Path, relative: str) -> EInvoice | None:
    path = root / relative
    return read_truth(path.with_name(path.name + ".truth.json")).invoice


def _good_bytes(einvoice_set: EInvoiceSet) -> bytes:
    return (einvoice_set.root / "good" / "good_01_single_rate.xml").read_bytes()


def _without(data: bytes, pattern: bytes) -> bytes:
    """The bytes with the first match of ``pattern`` removed."""
    result = re.sub(pattern, b"", data, count=1)
    assert result != data, pattern
    return result


def _replaced(data: bytes, pattern: bytes, new: bytes) -> bytes:
    """The bytes with the first match of ``pattern`` replaced by ``new``."""
    result = re.sub(pattern, lambda _match: new, data, count=1)
    assert result != data, pattern
    return result


def test_good_and_broken_invoices_equal_their_truth(einvoice_set: EInvoiceSet) -> None:
    checked = 0
    for item in einvoice_set.files:
        if item.group not in ("good", "broken"):
            continue
        result = read_einvoice(einvoice_set.root / item.path)
        truth = _truth_of(einvoice_set.root, item.path)
        assert result == ReadResult(ReadOutcome.INVOICE, truth), item.path
        checked += 1
    assert checked == 22


def test_bad_files_give_their_expected_outcome(einvoice_set: EInvoiceSet) -> None:
    checked = 0
    for item in einvoice_set.files:
        if item.group != "bad":
            continue
        path = einvoice_set.root / item.path
        if item.expected == "not_invoice":
            result = read_einvoice(path)
            assert result == ReadResult(ReadOutcome.NOT_INVOICE, None), item.path
        else:
            with pytest.raises(EXPECTED_ERRORS[item.expected]) as info:
                read_einvoice(path)
            assert CODE_RE.fullmatch(info.value.message), item.path
        checked += 1
    assert checked == 10


def test_bad_files_map_to_their_failure_reasons(einvoice_set: EInvoiceSet) -> None:
    reasons: dict[str, FailureReason] = {}
    for item in einvoice_set.files:
        if item.expected in EXPECTED_ERRORS:
            try:
                read_einvoice(einvoice_set.root / item.path)
            except (XmlUnsafeError, EInvoiceInvalidError) as exc:
                reasons[item.path] = failure_reason_for(exc)
    assert set(reasons.values()) == {FailureReason.XML_UNSAFE, FailureReason.EINVOICE_INVALID}
    assert all(
        reason is FailureReason.XML_UNSAFE
        for path, reason in reasons.items()
        if "_doctype" in path or "_huge" in path or "_deep" in path
    )


def test_namespace_and_envelope_variants_read_the_same_invoice(good_invoice: EInvoice) -> None:
    plain = build_xml_bytes(good_invoice, XmlLayout())
    for layout in (
        XmlLayout(namespace=True),
        XmlLayout(envelope=True),
        XmlLayout(envelope=True, namespace=True),
    ):
        assert read_einvoice_bytes(build_xml_bytes(good_invoice, layout)) == read_einvoice_bytes(
            plain
        )


def test_envelope_without_an_invoice_is_not_an_invoice() -> None:
    data = b'<?xml version="1.0" encoding="UTF-8"?>\n<TDiep><DLieu><Other/></DLieu></TDiep>\n'
    assert read_einvoice_bytes(data) == ReadResult(ReadOutcome.NOT_INVOICE, None)


def test_is_einvoice_root_is_true_for_invoice_heads(einvoice_set: EInvoiceSet) -> None:
    for item in einvoice_set.files:
        if item.group in ("good", "broken"):
            head = (einvoice_set.root / item.path).read_bytes()[:SNIFF_BYTES]
            assert is_einvoice_root(head), item.path


def test_is_einvoice_root_is_false_for_other_xml(einvoice_set: EInvoiceSet) -> None:
    catalog = (einvoice_set.root / "bad" / "bad_08_not_invoice.xml").read_bytes()
    assert not is_einvoice_root(catalog[:SNIFF_BYTES])
    assert not is_einvoice_root(b"")
    assert not is_einvoice_root(b"<!-- <HDon> --><Catalog/>")


def test_is_einvoice_root_accepts_an_envelope_head(good_invoice: EInvoice) -> None:
    head = build_xml_bytes(good_invoice, XmlLayout(envelope=True))[:SNIFF_BYTES]
    assert is_einvoice_root(head)


def test_missing_currency_defaults_to_vnd(einvoice_set: EInvoiceSet) -> None:
    invoice = read_einvoice_bytes(
        _without(_good_bytes(einvoice_set), rb"<DVTTe>[^<]*</DVTTe>")
    ).invoice
    assert invoice is not None
    assert invoice.currency == "VND"


@pytest.mark.parametrize(
    "element",
    ["KHMSHDon", "KHHDon", "SHDon", "NLap", "TgTTTBSo", "Ten"],
)
def test_missing_required_element_is_refused(einvoice_set: EInvoiceSet, element: str) -> None:
    data = _without(_good_bytes(einvoice_set), rf"<{element}>[^<]*</{element}>".encode())
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(data)
    assert info.value.message == f"missing:{element}"


@pytest.mark.parametrize("value", ["1e3", "NaN", "1,000", "Infinity", "abc", "--1", "1.2.3"])
def test_non_plain_numbers_are_refused(einvoice_set: EInvoiceSet, value: str) -> None:
    data = _replaced(
        _good_bytes(einvoice_set),
        rb"<SLuong>[^<]*</SLuong>",
        f"<SLuong>{value}</SLuong>".encode(),
    )
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(data)
    assert info.value.message == "bad_number:SLuong"


def test_signed_and_padded_plain_numbers_are_read_as_written(einvoice_set: EInvoiceSet) -> None:
    data = _replaced(
        _good_bytes(einvoice_set),
        rb"<TgTTTBSo>[^<]*</TgTTTBSo>",
        b"<TgTTTBSo>  +1500.50 </TgTTTBSo>",
    )
    invoice = read_einvoice_bytes(data).invoice
    assert invoice is not None
    assert invoice.total == Decimal("1500.50")


@pytest.mark.parametrize("value", ["2024-13-01", "2024-02-30", "01/02/2024", "2024-1-5"])
def test_bad_dates_are_refused(einvoice_set: EInvoiceSet, value: str) -> None:
    data = _replaced(
        _good_bytes(einvoice_set), rb"<NLap>[^<]*</NLap>", f"<NLap>{value}</NLap>".encode()
    )
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(data)
    assert info.value.message == "bad_date:NLap"


def test_unknown_adjustment_code_is_refused(einvoice_set: EInvoiceSet) -> None:
    related = _replaced(
        _good_bytes(einvoice_set),
        rb"<TTChung>",
        b"<TTChung><TTHDLQuan><TCHDon>9</TCHDon></TTHDLQuan>",
    )
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(related)
    assert info.value.message == "bad_value:TCHDon"


def test_adjustment_and_replacement_codes_map_to_their_kind(einvoice_set: EInvoiceSet) -> None:
    replaced = _replaced(
        _good_bytes(einvoice_set),
        rb"<TTChung>",
        b"<TTChung><TTHDLQuan><TCHDon>1</TCHDon><KHMSHDCLQuan>1</KHMSHDCLQuan>"
        b"<KHHDCLQuan>C24TAA</KHHDCLQuan><SHDCLQuan>7</SHDCLQuan></TTHDLQuan>",
    )
    invoice = read_einvoice_bytes(replaced).invoice
    assert invoice is not None
    assert invoice.kind is InvoiceKind.REPLACEMENT
    assert invoice.related_invoice == "1|C24TAA|7"


def test_text_is_nfc_normalised(einvoice_set: EInvoiceSet) -> None:
    good = _good_bytes(einvoice_set)
    invoice = read_einvoice_bytes(good).invoice
    assert invoice is not None
    seller = invoice.seller.name
    decomposed = unicodedata.normalize("NFD", seller)
    assert decomposed != seller
    data = good.replace(f"<Ten>{seller}</Ten>".encode(), f"<Ten>{decomposed}</Ten>".encode(), 1)
    again = read_einvoice_bytes(data).invoice
    assert again is not None
    assert again.seller.name == unicodedata.normalize("NFC", decomposed)
    assert again.seller.name == seller


def test_signing_date_is_read_only_under_the_signature_block(good_invoice: EInvoice) -> None:
    signed = build_xml_bytes(good_invoice, XmlLayout(signing_time="08:30:00"))
    invoice = read_einvoice_bytes(signed).invoice
    assert invoice is not None
    assert invoice.signature_present is True
    assert invoice.signing_date == good_invoice.signing_date
    assert isinstance(invoice.signing_date, date)


def test_error_messages_never_contain_document_text(einvoice_set: EInvoiceSet) -> None:
    secret = "Bí mật tài liệu"
    data = _replaced(
        _good_bytes(einvoice_set), rb"<SHDon>[^<]*</SHDon>", f"<SHDon/><x>{secret}</x>".encode()
    )
    try:
        read_einvoice_bytes(data)
    except EInvoiceInvalidError as exc:
        assert CODE_RE.fullmatch(exc.message), exc.message
        assert secret not in str(exc)
    else:
        pytest.fail("the file should have been refused")


def test_read_einvoice_reads_a_file_and_refuses_the_dtd(
    einvoice_set: EInvoiceSet, tmp_path: Path
) -> None:
    path = tmp_path / "copy.xml"
    path.write_bytes(_good_bytes(einvoice_set))
    assert read_einvoice(path).outcome is ReadOutcome.INVOICE
    path.write_bytes(b'<!DOCTYPE HDon [<!ENTITY e "x">]>\n<HDon/>')
    with pytest.raises(XmlUnsafeError) as info:
        read_einvoice(path)
    assert info.value.message == "dtd"


def test_discount_line_type_marks_the_line(einvoice_set: EInvoiceSet) -> None:
    good = _good_bytes(einvoice_set)
    before = read_einvoice_bytes(good).invoice
    assert before is not None
    assert not before.lines[0].is_discount_line
    data = _replaced(good, rb"<TChat>1</TChat>", b"<TChat>3</TChat>")
    after = read_einvoice_bytes(data).invoice
    assert after is not None
    assert after.lines[0].is_discount_line
    assert after.lines[0] == replace(before.lines[0], is_discount_line=True)


@pytest.mark.parametrize(
    "fragment",
    [
        b"<DVTTe>usd</DVTTe>",
        b"<DVTTe>US1</DVTTe>",
        b"<DVTTe>USD</DVTTe><TGia>0</TGia>",
        b"<DVTTe>USD</DVTTe><TGia>-1.5</TGia>",
    ],
    ids=["lower_case_currency", "digit_in_currency", "zero_rate", "negative_rate"],
)
def test_values_the_domain_refuses_give_a_fixed_code(
    einvoice_set: EInvoiceSet, fragment: bytes
) -> None:
    data = _replaced(_good_bytes(einvoice_set), rb"<DVTTe>[^<]*</DVTTe>", fragment)
    with pytest.raises(EInvoiceInvalidError) as info:
        read_einvoice_bytes(data)
    assert info.value.message == "invalid:fields"
