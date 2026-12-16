"""Reader and rule checks for the synthetic e-invoice tests (M13-T02).

``read_invoice`` maps one XML file to ``EInvoice`` with the standard library only, and
``_failing_rules`` recomputes every check of the design table. Both are test-side
re-implementations: the product reader (M13-T03) and checks (M13-T04) are not used here.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from docsearch.domain.invoice import EInvoice, InvoiceKind, InvoiceLine, Party, RateSummary
from docsearch.text.tax_code import is_valid_tax_code
from docsearch_testkit.vi_number_speller import spell

RATE_PATTERN = re.compile(r"KHAC:\d+(\.\d+)?%")


NUMERIC = {"0%": Decimal(0), "5%": Decimal(5), "8%": Decimal(8), "10%": Decimal(10)}


EXEMPT = ("KCT", "KKKNT")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(parent: ET.Element, name: str) -> ET.Element:
    for node in parent:
        if _local(node.tag) == name:
            return node
    raise KeyError(name)


def _text_of(parent: ET.Element, name: str) -> str | None:
    for node in parent:
        if _local(node.tag) == name:
            return node.text or ""
    return None


def _dec_of(parent: ET.Element, name: str) -> Decimal | None:
    text = _text_of(parent, name)
    return None if text is None else Decimal(text)


def _party_of(node: ET.Element, *, buyer: bool) -> Party:
    return Party(
        name=_text_of(node, "Ten") or "",
        tax_code=_text_of(node, "MST"),
        address=_text_of(node, "DChi"),
        buyer_name=_text_of(node, "HVTNMHang") if buyer else None,
    )


def _line_of(node: ET.Element) -> InvoiceLine:
    stt = _text_of(node, "STT")
    return InvoiceLine(
        number=None if stt is None else int(stt),
        name=_text_of(node, "THHDVu") or "",
        unit=_text_of(node, "DVTinh"),
        quantity=_dec_of(node, "SLuong"),
        unit_price=_dec_of(node, "DGia"),
        discount=_dec_of(node, "STCKhau"),
        amount=_dec_of(node, "ThTien"),
        vat_rate=_text_of(node, "TSuat"),
        is_discount_line=_text_of(node, "TChat") == "3",
    )


def _summary_of(node: ET.Element) -> RateSummary:
    return RateSummary(
        vat_rate=_text_of(node, "TSuat") or "",
        taxable_amount=_dec_of(node, "ThTien") or Decimal(0),
        vat_amount=_dec_of(node, "TThue"),
    )


def _kind_of(ttchung: ET.Element) -> tuple[InvoiceKind, str | None]:
    related = next((n for n in ttchung if _local(n.tag) == "TTHDLQuan"), None)
    if related is None:
        return InvoiceKind.ORIGINAL, None
    code = _text_of(related, "TCHDon")
    kind = InvoiceKind.ADJUSTMENT if code == "2" else InvoiceKind.REPLACEMENT
    parts = [_text_of(related, n) for n in ("KHMSHDCLQuan", "KHHDCLQuan", "SHDCLQuan")]
    return kind, "|".join(p or "" for p in parts)


def _hdon_of(root: ET.Element) -> ET.Element:
    """The HDon element: the root itself, or the one inside a TDiep envelope."""
    if _local(root.tag) == "HDon":
        return root
    return next(node for node in root.iter() if _local(node.tag) == "HDon")


def read_invoice(path: Path) -> EInvoice:
    """Map one XML file to ``EInvoice`` with the standard library (independent of the product)."""
    root = ET.parse(path).getroot()
    hdon = _hdon_of(root)
    dlhdon = _child(hdon, "DLHDon")
    ttchung = _child(dlhdon, "TTChung")
    ndhdon = _child(dlhdon, "NDHDon")
    toan = _child(ndhdon, "TToan")
    goods = _child(ndhdon, "DSHHDVu")
    kind, related = _kind_of(ttchung)
    signed = next((n for n in hdon if _local(n.tag) == "DSCKS"), None)
    signing = None
    if signed is not None:
        stamp = next(n.text for n in signed.iter() if _local(n.tag) == "SigningTime")
        signing = date.fromisoformat((stamp or "")[:10])
    summaries = _child(toan, "THTTLTSuat")
    return EInvoice(
        form=_text_of(ttchung, "KHMSHDon") or "",
        serial=_text_of(ttchung, "KHHDon") or "",
        number=_text_of(ttchung, "SHDon") or "",
        issue_date=date.fromisoformat(_text_of(ttchung, "NLap") or ""),
        currency=_text_of(ttchung, "DVTTe") or "",
        seller=_party_of(_child(ndhdon, "NBan"), buyer=False),
        buyer=_party_of(_child(ndhdon, "NMua"), buyer=True),
        lines=tuple(_line_of(n) for n in goods if _local(n.tag) == "HHDVu"),
        rate_summaries=tuple(_summary_of(n) for n in summaries if _local(n.tag) == "LTSuat"),
        subtotal=_dec_of(toan, "TgTCThue"),
        vat_total=_dec_of(toan, "TgTThue"),
        discount_total=_dec_of(toan, "TTCKTMai"),
        total=_dec_of(toan, "TgTTTBSo") or Decimal(0),
        total_in_words=_text_of(toan, "TgTTTBChu"),
        exchange_rate=_dec_of(ttchung, "TGia"),
        signing_date=signing,
        tax_authority_code=_text_of(hdon, "MCCQT"),
        signature_present=signed is not None,
        kind=kind,
        related_invoice=related,
    )


def _unit(currency: str) -> Decimal:
    return Decimal(1) if currency == "VND" else Decimal("0.01")


def _words(total: Decimal, currency: str) -> str:
    if currency == "VND":
        return f"{spell(int(total))} đồng chẵn"
    dollars, cents = divmod(int(total * 100), 100)
    text = f"{spell(dollars)} đô la Mỹ"
    return f"{text} {spell(cents)} xu" if cents else text


def _rate_ok(rate: str) -> bool:
    return rate in NUMERIC or rate in EXEMPT or RATE_PATTERN.fullmatch(rate) is not None


def _failing_rules(inv: EInvoice) -> set[str]:
    """Recompute the checks of the design table; return the codes that fail."""
    failed: set[str] = set()
    parties = (inv.seller, inv.buyer)
    if any(p.tax_code is not None and not is_valid_tax_code(p.tax_code) for p in parties):
        failed.add("tax_code")
    unit = _unit(inv.currency)
    goods = [item for item in inv.lines if not item.is_discount_line]
    discounts = [item for item in inv.lines if item.is_discount_line]
    for item in goods:
        if item.quantity is not None and item.unit_price is not None:
            exact = (item.quantity * item.unit_price).quantize(unit, ROUND_HALF_UP)
            if exact != item.amount:
                failed.add("line_amount")
    if _rate_sums_fail(inv, goods, discounts, unit):
        failed.add("rate_sum")
    if not _total_ok(inv):
        failed.add("total")
    rates = [item.vat_rate for item in inv.lines] + [s.vat_rate for s in inv.rate_summaries]
    if not all(_rate_ok(str(rate)) for rate in rates):
        failed.add("vat_rate")
    if _dates_fail(inv):
        failed.add("date")
    if inv.total_in_words != _words(inv.total, inv.currency):
        failed.add("words")
    if inv.currency != "VND" and inv.exchange_rate is None:
        failed.add("currency")
    return failed


def _total_ok(inv: EInvoice) -> bool:
    """Total = subtotal + VAT, or subtotal + VAT - discount (both readings are accepted)."""
    subtotal = inv.subtotal if inv.subtotal is not None else Decimal(0)
    vat = inv.vat_total if inv.vat_total is not None else Decimal(0)
    discount = inv.discount_total or Decimal(0)
    return inv.total in (subtotal + vat, subtotal + vat - discount)


def _rate_sums_fail(
    inv: EInvoice, goods: list[InvoiceLine], discounts: list[InvoiceLine], unit: Decimal
) -> bool:
    """Per rate: base = goods less discount lines of that rate; VAT = base x rate +- 1 unit."""
    summaries = {s.vat_rate: s for s in inv.rate_summaries}
    if {item.vat_rate for item in (*goods, *discounts)} - set(summaries):
        return True
    for rate, summary in summaries.items():
        base = sum((i.amount or Decimal(0) for i in goods if i.vat_rate == rate), Decimal(0))
        base -= sum((i.amount or Decimal(0) for i in discounts if i.vat_rate == rate), Decimal(0))
        if base != summary.taxable_amount:
            return True
        if rate in EXEMPT:
            if summary.vat_amount is not None:
                return True
        elif rate in NUMERIC:
            expected = (base * NUMERIC[rate] / Decimal(100)).quantize(unit, ROUND_HALF_UP)
            if summary.vat_amount is None or abs(summary.vat_amount - expected) > unit:
                return True
    return False


def _dates_fail(inv: EInvoice) -> bool:
    if not date(2018, 1, 1) <= inv.issue_date <= date.today():
        return True
    return inv.signing_date is not None and inv.signing_date < inv.issue_date


def _depth(node: ET.Element) -> int:
    best = 1
    stack = [(node, 1)]
    while stack:
        current, level = stack.pop()
        best = max(best, level)
        stack.extend((child, level + 1) for child in current)
    return best


def _text_of_first(root: ET.Element, name: str) -> str:
    return next(n.text or "" for n in root.iter() if _local(n.tag) == name)
