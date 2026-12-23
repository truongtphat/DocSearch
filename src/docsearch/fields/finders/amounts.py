"""Amount finder (M15-T05): money written with a currency word, and amounts in words.

An amount has a currency word after it (đ, đồng, VND, VNĐ, USD, US$, $, EUR, €; "dong" only
after a grouped number) or before it (VND, VNĐ, USD, US$, $, EUR, €), or it follows a value
label given by the caller (then the currency is ``""`` with the doubt ``no_currency``). Words
are decided on the original text (``currency.py``). Vietnamese separators are read first for VND:
"1.250.000 đồng" and "1,250,000 VND" are grouped, and a single separator with three digits after
it is thousands. For other currencies "USD 12,500.00" is grouped, and a single separator with
three digits after it gets the doubt ``ambiguous_separator``. A VND amount below 1000 gives
nothing. Percentages, dates, phone numbers, tax codes and article numbers are not amounts. OCR
repairs and joined digit groups carry their doubts. ``find_amount_in_words`` reads
"(Bằng chữ: ...)". Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from docsearch.domain.document_fields import TextSpan
from docsearch.fields.base import PageText
from docsearch.fields.finders.base import (
    AMBIGUOUS_SEPARATOR,
    DIGIT_REPAIRED,
    NO_CURRENCY,
    SPACING_REPAIRED,
    AmountFound,
    repair_digits,
    strip_span,
)
from docsearch.fields.finders.currency import (
    currency_code,
    currency_pattern,
    is_real_number,
    money_tail_ok,
)
from docsearch.fields.finders.labels import LabelHit, after_label
from docsearch.fields.matching import fold
from docsearch.text.languages.vi.number_words import parse_vietnamese_number

MIN_PLAIN_DIGITS_NOT_AMOUNT: Final = 10  # a long plain digit run is a code, not an amount
MIN_VND_AMOUNT: Final = 1000  # a smaller VND amount is a count, not money
# Bounded, so that a long run of letters or groups cannot make the search slow.
_NUMBER: Final = r"[0-9oil|sb]{1,15}(?:[.,]\s?[0-9oil|sb]{1,15}){0,8}"
_CURRENCY: Final = currency_pattern()
_SUFFIX_RE: Final = re.compile(
    r"(?<![\w./,\-])(?P<num>"
    + _NUMBER
    + r")(?![./,\-]\d)(?:[.,]\s*-)?\s*(?:viet nam\s+)?\(?\s*(?P<cur>"
    + _CURRENCY
    + r")"
)
_PREFIX_RE: Final = re.compile(
    r"(?<!\w)(?P<cur>" + _CURRENCY + r")\s*(?P<num>" + _NUMBER + r")(?![\w]|[./,\-]\d)"
)
# Between a value label and its amount: linking words and a remark in brackets ("(đã bao gồm
# VAT)"), folded. Words of another amount are not linking words, so they stop the match.
_LABEL_LINK: Final = r"(?:[\s:]*(?:\([^()\n]{0,60}\)|cua hop dong|cua thoa thuan|la|bang)(?!\w))*"
_LABEL_NUMBER_RE: Final = re.compile(
    r"\s*" + _LABEL_LINK + r"[\s:]*(?P<num>" + _NUMBER + r")(?:\s*(?P<cur>" + _CURRENCY + r"))?"
)
_REFERENCE_WINDOW: Final = 16
_REFERENCE_RE: Final = re.compile(
    r"(?<!\w)(dieu|khoan|muc|trang|thang|nam|ngay|lan|so|phu luc)\s*$"
)
_SPACED_SEPARATOR_RE: Final = re.compile(r"([.,])\s")
_VND_INT_RE: Final = re.compile(r"\d+|\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3})+")
_VND_DEC_RE: Final = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{1,2}")
_FOREIGN_DEC_RE: Final = re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{1,2}")
_FOREIGN_THREE_RE: Final = re.compile(r"\d+\.\d{3}")
_FOREIGN_INT_RE: Final = re.compile(r"\d+|\d{1,3}(?:,\d{3})+")
_SINGLE_GROUP_RE: Final = re.compile(r"\d{1,3},\d{3}")
_WORDS_RE: Final = re.compile(r"\(\s*bang chu\s*:?\s*(?P<body>[^()]{1,300})\)")
_DOLLAR_TAIL_RE: Final = re.compile(r"\s*(?:do la my|usd)\s*$")
_WORDS_CURRENCY: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (re.compile(r"(?<!\w)(usd|dola|do la)(?!\w)"), "USD"),
    (re.compile(r"(?<!\w)(dong|vnd)(?!\w)"), "VND"),
)


def _read_vnd(clean: str) -> tuple[Decimal, tuple[str, ...]] | None:
    if _VND_INT_RE.fullmatch(clean):
        return Decimal(clean.replace(".", "").replace(",", "")), ()
    if _VND_DEC_RE.fullmatch(clean):
        return Decimal(clean.replace(".", "").replace(",", ".")), ()
    return None


def _read_foreign(clean: str) -> tuple[Decimal, tuple[str, ...]] | None:
    if _FOREIGN_DEC_RE.fullmatch(clean):
        return Decimal(clean.replace(",", "")), ()
    if _FOREIGN_THREE_RE.fullmatch(clean):
        return Decimal(clean), (AMBIGUOUS_SEPARATOR,)
    if _FOREIGN_INT_RE.fullmatch(clean):
        doubt = (AMBIGUOUS_SEPARATOR,) if _SINGLE_GROUP_RE.fullmatch(clean) else ()
        return Decimal(clean.replace(",", "")), doubt
    return None


def read_number(clean: str, code: str) -> tuple[Decimal, tuple[str, ...]] | None:
    """The value of a clean number (digits and separators only) in the rules of ``code``.

    None when the number does not fit the rules. A plain run of 10 or more digits is a code.
    """
    if clean.isdigit() and len(clean) >= MIN_PLAIN_DIGITS_NOT_AMOUNT:
        return None
    if code == "VND":
        return _read_vnd(clean)
    return _read_foreign(clean)


def _clean(raw: str) -> tuple[str, list[str]] | None:
    """The number with the spaces after separators joined and OCR letters read as digits."""
    doubts: list[str] = []
    joined = _SPACED_SEPARATOR_RE.sub(r"\1", raw)
    if joined != raw:
        doubts.append(SPACING_REPAIRED)
    repaired = repair_digits((joined,))
    if repaired is None:
        return None
    (clean,), changed = repaired
    if changed:
        doubts.append(DIGIT_REPAIRED)
    return clean, doubts


def _not_an_amount_here(folded: str, start: int) -> bool:
    """True when the number at ``start`` is a fragment: a word such as "Điều" or "Trang" comes
    before it, or digits end just before it after one space (a group split by a space, "89.98
    6.000", whose true value is not on the page as written)."""
    head = folded[:start]
    stripped = head.rstrip()
    split_group = len(head) > len(stripped) and stripped[-1:].isdigit()
    return split_group or _REFERENCE_RE.search(head[-_REFERENCE_WINDOW:]) is not None


def _found_amount(
    page: PageText, span: tuple[int, int], value: Decimal, doubts: tuple[str, ...], code: str
) -> AmountFound:
    return AmountFound(
        value=value,
        raw=page.text[span[0] : span[1]],
        page=page.number,
        span=TextSpan(span[0], span[1]),
        doubts=doubts,
        currency=code,
    )


def _read_item(
    page: PageText,
    span: tuple[int, int],
    rules: str,
    currency: str,
    extra: Sequence[str] = (),
) -> AmountFound | None:
    """The amount of the number at ``span`` read by the separator rules of ``rules``, or None."""
    cleaned = _clean(page.text[span[0] : span[1]])
    if cleaned is None:
        return None
    clean, doubts = cleaned
    read = read_number(clean, rules)
    if read is None:
        return None
    value, more = read
    if rules == "VND" and value < MIN_VND_AMOUNT:
        return None
    return _found_amount(page, span, value, (*doubts, *more, *extra), currency)


def _amount(
    page: PageText, folded: str, span: tuple[int, int], cur: tuple[int, int], *, suffix: bool
) -> AmountFound | None:
    """An amount for the number at ``span`` with the currency word at ``cur``, or None."""
    raw = page.text[span[0] : span[1]]
    if not is_real_number(raw) or _not_an_amount_here(folded, span[0]):
        return None
    grouped = any(ch in ".," for ch in raw)
    code = currency_code(page.text[cur[0] : cur[1]], suffix=suffix, grouped=grouped)
    if code is None:
        return None
    if suffix and not money_tail_ok(folded, cur[1], plain=not grouped):
        return None
    return _read_item(page, span, code, code)


def _currency_matches(page: PageText, folded: str) -> dict[int, AmountFound]:
    """Amounts with a currency word after or before the number, keyed by their start."""
    found: dict[int, AmountFound] = {}
    for pattern, suffix in ((_SUFFIX_RE, True), (_PREFIX_RE, False)):
        for match in pattern.finditer(folded):
            item = _amount(page, folded, match.span("num"), match.span("cur"), suffix=suffix)
            if item is not None:
                found.setdefault(item.span.start, item)
    return found


def _label_matches(
    page: PageText, labels: Sequence[str], hits: Sequence[LabelHit] | None
) -> dict[int, AmountFound]:
    """Amounts at the start of the passage after a value label, keyed by their start."""
    found: dict[int, AmountFound] = {}
    folded = fold(page.text)
    for hit in after_label(page, labels) if hits is None else hits:
        match = _LABEL_NUMBER_RE.match(folded, hit.span.start, hit.span.end)
        if match is None or _unit_follows(folded, match, hit.span.end):
            continue
        item = _label_amount(page, folded, match)
        if item is not None:
            found.setdefault(match.start("num"), item)
    return found


def _unit_follows(folded: str, match: re.Match[str], end: int) -> bool:
    """True for a number with a word after it and no currency: "15 tháng" is not an amount."""
    rest = folded[match.end("num") : end].lstrip()
    return match.group("cur") is None and rest[:1].isalpha()


def _label_amount(page: PageText, folded: str, match: re.Match[str]) -> AmountFound | None:
    """A number after a label; its currency is the word after it, or none (a doubt)."""
    span = match.span("num")
    if match.group("cur") is not None:
        return _amount(page, folded, span, match.span("cur"), suffix=True)
    if not is_real_number(page.text[span[0] : span[1]]) or _not_an_amount_here(folded, span[0]):
        return None
    return _read_item(page, span, "VND", "", (NO_CURRENCY,))


def find_amounts(
    page: PageText,
    value_labels: Sequence[str] = (),
    *,
    hits: Sequence[LabelHit] | None = None,
) -> tuple[AmountFound, ...]:
    """Every amount of the page, in page order. ``value_labels`` introduce amounts with no
    currency word; such an amount carries the doubt ``no_currency``. ``hits`` are the passages
    after ``value_labels`` when the caller has them already (``after_label`` gives them)."""
    folded = fold(page.text)
    found = _currency_matches(page, folded)
    for start, item in _label_matches(page, value_labels, hits).items():
        found.setdefault(start, item)
    return tuple(found[key] for key in sorted(found))


def _words_currency(body: str) -> str | None:
    folded = fold(body)
    for pattern, code in _WORDS_CURRENCY:
        if pattern.search(folded):
            return code
    return None


def _without_dollar_tail(body: str) -> str:
    """The words without a trailing "đô la Mỹ" or "USD", which the number reader does not know."""
    tail = _DOLLAR_TAIL_RE.search(fold(body))
    return body if tail is None else body[: tail.start()]


def find_amount_in_words(page: PageText) -> tuple[AmountFound, ...]:
    """Amounts written in words in "(Bằng chữ: ...)", read by ``parse_vietnamese_number``.

    The currency comes from the words (đồng, VNĐ, US dollars); without one, nothing is read.
    Unreadable words give nothing.
    """
    folded = fold(page.text)
    found: list[AmountFound] = []
    for match in _WORDS_RE.finditer(folded):
        start, end = strip_span(page.text, *match.span("body"))
        body = page.text[start:end]
        value = parse_vietnamese_number(_without_dollar_tail(body))
        code = _words_currency(body)
        if value is not None and code is not None and start < end:
            found.append(_found_amount(page, (start, end), Decimal(value), (), code))
    return tuple(found)
