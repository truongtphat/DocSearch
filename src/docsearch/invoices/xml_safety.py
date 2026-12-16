"""Refuse hostile e-invoice XML before it is parsed (M13-T03).

Order of use: ``read_capped`` (size limit, one read-only open), ``check_no_dtd`` (no DOCTYPE
or ENTITY declarations in any encoding), then ``parse_safely`` (pull parser, nesting limit).
Errors carry a short code as the message; nothing from the file is ever put into an error.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

from docsearch.common.errors import EInvoiceInvalidError, XmlUnsafeError

MAX_BYTES: Final = 5 * 1024 * 1024
MAX_DEPTH: Final = 64
_CHUNK: Final = 64 * 1024
# NUL bytes are removed before the search, so UTF-16 and UTF-32 text (every ASCII character
# followed by NUL bytes) is searched the same way as UTF-8 and single-byte code pages.
_DECLARATION_RE: Final = re.compile(rb"<!(?:doctype|entity)", re.IGNORECASE)


def read_capped(path: Path) -> bytes:
    """Read the whole file with one read-only open; more than ``MAX_BYTES`` is refused."""
    chunks: list[bytes] = []
    total = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(_CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_BYTES:
                raise XmlUnsafeError("too_large", path=path)
            chunks.append(chunk)
    return b"".join(chunks)


def check_no_dtd(data: bytes) -> None:
    """Refuse any ``<!DOCTYPE`` or ``<!ENTITY`` declaration, whatever the encoding."""
    if _DECLARATION_RE.search(data.replace(b"\x00", b"")) is not None:
        raise XmlUnsafeError("dtd")


def parse_safely(data: bytes) -> ElementTree.Element:
    """Parse with the pull parser, fed in chunks, refusing nesting deeper than ``MAX_DEPTH``.

    Raises ``XmlUnsafeError("too_deep")``; ``EInvoiceInvalidError`` with ``not_well_formed``
    or ``bad_encoding`` (an encoding name the declaration gives that Python does not know).
    """
    parser: ElementTree.XMLPullParser[ElementTree.Element] = ElementTree.XMLPullParser(
        events=("start", "end")
    )
    root: ElementTree.Element | None = None
    depth = 0
    try:
        for offset in range(0, len(data), _CHUNK):
            parser.feed(data[offset : offset + _CHUNK])
            depth, root = _drain(parser, depth, root)
        parser.close()
        depth, root = _drain(parser, depth, root)
    except ElementTree.ParseError as exc:
        raise EInvoiceInvalidError("not_well_formed") from exc
    except LookupError as exc:
        # The XML declaration names an encoding that does not exist.
        raise EInvoiceInvalidError("bad_encoding") from exc
    if root is None or depth != 0:
        raise EInvoiceInvalidError("not_well_formed")
    return root


def _drain(
    parser: ElementTree.XMLPullParser[ElementTree.Element],
    depth: int,
    root: ElementTree.Element | None,
) -> tuple[int, ElementTree.Element | None]:
    """Apply every pending parser event: track the depth and keep the first element as root."""
    for event in parser.read_events():
        item = event[-1]
        if event[0] == "end":
            depth -= 1
            continue
        if depth + 1 > MAX_DEPTH:
            raise XmlUnsafeError("too_deep")
        depth += 1
        if root is None and isinstance(item, ElementTree.Element):
            root = item
    return depth, root
