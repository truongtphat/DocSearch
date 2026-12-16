"""Read one e-invoice XML file into ``EInvoice``, exactly as written (M13-T03, D-085).

``HDon`` is the root, or ``TDiep/DLieu/HDon`` in an envelope; any other XML is "not an
invoice", not a failure. Nothing is computed: no sums, no rounding, no defaults except the
currency (``VND`` when ``DVTTe`` is absent). Refusals raise ``XmlUnsafeError`` and bad content
raises ``EInvoiceInvalidError``; both carry codes only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Final
from xml.etree.ElementTree import Element

from docsearch.common.errors import EInvoiceInvalidError
from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary
from docsearch.invoices.xml_fields import (
    child,
    children,
    decimal_field,
    field,
    first_descendant,
    integer_field,
    local_name,
    parse_date,
    required_date,
    required_decimal,
    required_text,
    text,
    walk,
)
from docsearch.invoices.xml_safety import check_no_dtd, parse_safely, read_capped

SNIFF_BYTES: Final = 4096
DEFAULT_CURRENCY: Final = "VND"
DISCOUNT_LINE_TYPE: Final = "3"
_INVOICE_ROOT: Final = "HDon"
_ENVELOPE_ROOT: Final = "TDiep"
_ENVELOPE_BODY: Final = "DLieu"
_RELATED_KINDS: Final = {"1": InvoiceKind.REPLACEMENT, "2": InvoiceKind.ADJUSTMENT}
_COMMENT_RE: Final = re.compile(rb"<!--.*?-->", re.DOTALL)
_START_TAG_RE: Final = re.compile(rb"<(?:[A-Za-z_][\w.\-]*:)?([A-Za-z_][\w.\-]*)")


class ReadOutcome(StrEnum):
    """What a file holds: an e-invoice, or another XML document."""

    INVOICE = "invoice"
    NOT_INVOICE = "not_invoice"


@dataclass(frozen=True, slots=True)
class ReadResult:
    """The outcome of reading one file; ``invoice`` is set only for ``ReadOutcome.INVOICE``."""

    outcome: ReadOutcome
    invoice: EInvoice | None


def read_einvoice(path: Path) -> ReadResult:
    """Read the file at ``path`` (one read-only open) and map it to an invoice or "not invoice"."""
    return read_einvoice_bytes(read_capped(path))


def read_einvoice_bytes(data: bytes) -> ReadResult:
    """Refuse hostile bytes, parse them safely and map the invoice element, if there is one."""
    check_no_dtd(data)
    hdon = _invoice_element(parse_safely(data))
    if hdon is None:
        return ReadResult(ReadOutcome.NOT_INVOICE, None)
    try:
        invoice = _map_invoice(hdon)
    except ValueError as exc:
        # Dataclass validation (EInvoice, InvoiceLine, ...) with a fixed code, never the message.
        raise EInvoiceInvalidError("invalid:fields") from exc
    return ReadResult(ReadOutcome.INVOICE, invoice)


def is_einvoice_root(data_head: bytes) -> bool:
    """Cheap sniff of the first bytes: is the first element ``HDon`` or ``TDiep``?"""
    head = _COMMENT_RE.sub(b"", data_head[:SNIFF_BYTES].replace(b"\x00", b""))
    match = _START_TAG_RE.search(head)
    return match is not None and match.group(1).decode("ascii") in (_INVOICE_ROOT, _ENVELOPE_ROOT)


def _invoice_element(root: Element) -> Element | None:
    name = local_name(root.tag)
    if name == _INVOICE_ROOT:
        return root
    if name == _ENVELOPE_ROOT:
        return walk(root, _ENVELOPE_BODY, _INVOICE_ROOT)
    return None


def _map_invoice(hdon: Element) -> EInvoice:
    ttc = walk(hdon, "DLHDon", "TTChung")
    ndhdon = walk(hdon, "DLHDon", "NDHDon")
    ttoan = child(ndhdon, "TToan")
    kind, related = _kind_and_related(ttc)
    signature_present, signing_date = _signature(child(hdon, "DSCKS"))
    return EInvoice(
        form=required_text(ttc, "KHMSHDon"),
        serial=required_text(ttc, "KHHDon"),
        number=required_text(ttc, "SHDon"),
        issue_date=required_date(ttc, "NLap"),
        currency=field(ttc, "DVTTe") or DEFAULT_CURRENCY,
        seller=_seller(child(ndhdon, "NBan")),
        buyer=_buyer(child(ndhdon, "NMua")),
        lines=tuple(_line(item) for item in children(child(ndhdon, "DSHHDVu"), "HHDVu")),
        rate_summaries=tuple(
            _rate(item) for item in children(child(ttoan, "THTTLTSuat"), "LTSuat")
        ),
        subtotal=decimal_field(ttoan, "TgTCThue"),
        vat_total=decimal_field(ttoan, "TgTThue"),
        discount_total=decimal_field(ttoan, "TTCKTMai"),
        total=required_decimal(ttoan, "TgTTTBSo"),
        total_in_words=field(ttoan, "TgTTTBChu"),
        exchange_rate=decimal_field(ttc, "TGia"),
        signing_date=signing_date,
        tax_authority_code=field(hdon, "MCCQT"),
        signature_present=signature_present,
        kind=kind,
        related_invoice=related,
    )


def _kind_and_related(ttc: Element | None) -> tuple[InvoiceKind, str | None]:
    """Original, or the adjusted/replaced invoice from ``TTHDLQuan`` (TCHDon 1 or 2)."""
    related = child(ttc, "TTHDLQuan")
    if related is None:
        return InvoiceKind.ORIGINAL, None
    code = field(related, "TCHDon")
    if code is None:
        raise EInvoiceInvalidError("missing:TCHDon")
    kind = _RELATED_KINDS.get(code)
    if kind is None:
        raise EInvoiceInvalidError("bad_value:TCHDon")
    form = required_text(related, "KHMSHDCLQuan")
    serial = required_text(related, "KHHDCLQuan")
    number = required_text(related, "SHDCLQuan")
    return kind, f"{form}|{serial}|{number}"


def _signature(dscks: Element | None) -> tuple[bool, date | None]:
    """Signature present (a ``Signature`` under DSCKS) and the signing date; not verified."""
    if dscks is None:
        return False, None
    present = any(local_name(item.tag) == "Signature" for item in dscks.iter())
    signing_time = first_descendant(child(dscks, "NBan"), "SigningTime")
    return present, parse_date(text(signing_time), "SigningTime")


def _seller(node: Element | None) -> Party:
    return Party(
        name=required_text(node, "Ten"),
        tax_code=field(node, "MST"),
        address=field(node, "DChi"),
    )


def _buyer(node: Element | None) -> Party:
    """A buyer is named by ``Ten`` (a company or a person) or, failing that, ``HVTNMHang``."""
    person = field(node, "HVTNMHang")
    name = field(node, "Ten") or person
    if name is None:
        raise EInvoiceInvalidError("missing:Ten")
    return Party(
        name=name,
        tax_code=field(node, "MST"),
        address=field(node, "DChi"),
        buyer_name=person,
    )


def _line(node: Element) -> InvoiceLine:
    return InvoiceLine(
        number=integer_field(node, "STT"),
        name=required_text(node, "THHDVu"),
        unit=field(node, "DVTinh"),
        quantity=decimal_field(node, "SLuong"),
        unit_price=decimal_field(node, "DGia"),
        discount=decimal_field(node, "STCKhau"),
        amount=decimal_field(node, "ThTien"),
        vat_rate=field(node, "TSuat"),
        is_discount_line=field(node, "TChat") == DISCOUNT_LINE_TYPE,
    )


def _rate(node: Element) -> RateSummary:
    return RateSummary(
        vat_rate=required_text(node, "TSuat"),
        taxable_amount=required_decimal(node, "ThTien"),
        vat_amount=decimal_field(node, "TThue"),
    )
