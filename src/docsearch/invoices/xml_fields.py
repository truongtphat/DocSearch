"""Field helpers for the e-invoice reader (M13-T03): find elements, read values as written.

Elements are matched by local name (namespaces ignored). Text is stripped and NFC-normalised;
an empty element counts as absent. Numbers must be plain decimals and dates ISO dates. Errors
carry the element name and a code only, never the value.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Final
from xml.etree.ElementTree import Element

from docsearch.common.errors import EInvoiceInvalidError
from docsearch.text.normalize import to_nfc

_DECIMAL_RE: Final = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
_INTEGER_RE: Final = re.compile(r"[0-9]+")
_DATE_RE: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATE_LENGTH: Final = 10


def local_name(tag: str) -> str:
    """The tag without its ``{namespace}`` part."""
    return tag.rsplit("}", 1)[-1]


def child(parent: Element | None, name: str) -> Element | None:
    """The first direct child whose local name is ``name``; None when absent or no parent."""
    if parent is None:
        return None
    for item in parent:
        if local_name(item.tag) == name:
            return item
    return None


def children(parent: Element | None, name: str) -> list[Element]:
    """All direct children whose local name is ``name``, in document order."""
    if parent is None:
        return []
    return [item for item in parent if local_name(item.tag) == name]


def first_descendant(parent: Element | None, name: str) -> Element | None:
    """The first element (parent included) whose local name is ``name``, in document order."""
    if parent is None:
        return None
    for item in parent.iter():
        if local_name(item.tag) == name:
            return item
    return None


def walk(parent: Element | None, *names: str) -> Element | None:
    """Follow direct children by local name, one name per level; None when any step is absent."""
    node = parent
    for name in names:
        node = child(node, name)
    return node


def text(node: Element | None) -> str | None:
    """Stripped, NFC-normalised text of ``node``; None when the node is absent or empty."""
    if node is None or node.text is None:
        return None
    value = to_nfc(node.text.strip())
    return value or None


def field(parent: Element | None, name: str) -> str | None:
    """Text of the direct child ``name``; None when absent or empty."""
    return text(child(parent, name))


def required_text(parent: Element | None, name: str) -> str:
    """Text of the direct child ``name``; a missing or empty one is refused."""
    value = field(parent, name)
    if value is None:
        raise EInvoiceInvalidError(f"missing:{name}")
    return value


def parse_decimal(value: str | None, name: str) -> Decimal | None:
    """A plain decimal (no exponent, no sign words, no separators); None for None."""
    if value is None:
        return None
    if _DECIMAL_RE.fullmatch(value) is None:
        raise EInvoiceInvalidError(f"bad_number:{name}")
    return Decimal(value)


def decimal_field(parent: Element | None, name: str) -> Decimal | None:
    """Plain decimal of the direct child ``name``; None when absent."""
    return parse_decimal(field(parent, name), name)


def required_decimal(parent: Element | None, name: str) -> Decimal:
    """Plain decimal of the direct child ``name``; a missing one is refused."""
    value = decimal_field(parent, name)
    if value is None:
        raise EInvoiceInvalidError(f"missing:{name}")
    return value


def integer_field(parent: Element | None, name: str) -> int | None:
    """Plain non-negative integer of the direct child ``name``; None when absent."""
    value = field(parent, name)
    if value is None:
        return None
    if _INTEGER_RE.fullmatch(value) is None:
        raise EInvoiceInvalidError(f"bad_number:{name}")
    return int(value)


def parse_date(value: str | None, name: str) -> date | None:
    """The date part (first ten characters) of an ISO value; None for None."""
    if value is None:
        return None
    day = value[:_DATE_LENGTH]
    if _DATE_RE.fullmatch(day) is None:
        raise EInvoiceInvalidError(f"bad_date:{name}")
    try:
        return date.fromisoformat(day)
    except ValueError as exc:
        raise EInvoiceInvalidError(f"bad_date:{name}") from exc


def required_date(parent: Element | None, name: str) -> date:
    """Date of the direct child ``name``; a missing one is refused."""
    value = parse_date(field(parent, name), name)
    if value is None:
        raise EInvoiceInvalidError(f"missing:{name}")
    return value
