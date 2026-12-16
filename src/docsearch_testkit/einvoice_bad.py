"""Hostile and bad synthetic e-invoice files, written as bytes (M13-T02).

Each file is derived from one valid invoice (``valid``) or written from scratch. Expected
outcomes: ``xml_unsafe`` (refused before parsing: DOCTYPE or entities, size over 5 MB, nesting
depth over 64), ``einvoice_invalid`` (truncated, wrong bytes for the declared encoding, a
missing field, a bad number) and ``not_invoice`` (another XML document). Never a valid tax code
is needed here; the content is fictional.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

XML_DECLARATION: Final = b'<?xml version="1.0" encoding="UTF-8"?>\n'
HUGE_PADDING: Final = 5_500_000
NESTING_DEPTH: Final = 200
UNSAFE: Final = "xml_unsafe"
INVALID: Final = "einvoice_invalid"
NOT_INVOICE: Final = "not_invoice"
_SHDON: Final = re.compile(rb"<SHDon>[^<]*</SHDon>")
_QUANTITY: Final = re.compile(rb"<SLuong>[^<]*</SLuong>")


@dataclass(frozen=True, slots=True)
class BadFile:
    """One hostile or bad file: its name without extension, its bytes and the expected outcome."""

    name: str
    data: bytes
    expected: str


def _body(valid: bytes) -> bytes:
    """The valid invoice without its XML declaration."""
    return valid.split(b"?>", 1)[1].lstrip()


def _doctype(valid: bytes) -> bytes:
    decl = b'<!DOCTYPE HDon [<!ENTITY note "text">]>\n'
    return XML_DECLARATION + decl + _body(valid)


def _billion_laughs() -> bytes:
    """Three levels of ten references each: refused before any expansion."""
    entities = ['<!ENTITY lol0 "lol">']
    for level in range(1, 4):
        entities.append(f'<!ENTITY lol{level} "{f"&lol{level - 1};" * 10}">')
    dtd = "".join(entities)
    return XML_DECLARATION + f"<!DOCTYPE lolz [{dtd}]>\n<lolz>&lol3;</lolz>\n".encode()


def _external(valid: bytes) -> bytes:
    decl = b'<!DOCTYPE HDon [<!ENTITY ext SYSTEM "file:///C:/Windows/win.ini">]>\n'
    return XML_DECLARATION + decl + _body(valid).replace(b"<NLap>", b"<NLap>&ext;")


def _deep() -> bytes:
    opening = b"<Level>" * NESTING_DEPTH
    closing = b"</Level>" * NESTING_DEPTH
    return XML_DECLARATION + b"<HDon>" + opening + closing + b"</HDon>\n"


def _huge(valid: bytes) -> bytes:
    padding = b"<!--" + b"x" * HUGE_PADDING + b"-->\n"
    return XML_DECLARATION + padding + _body(valid)


def _truncated(valid: bytes) -> bytes:
    return valid[: len(valid) // 2]


def _wrong_encoding(valid: bytes) -> bytes:
    """Declared UTF-8, but the text is written in cp1258 (a Vietnamese code page)."""
    text = valid.decode("utf-8")
    return text.encode("cp1258", errors="replace")


def _not_invoice() -> bytes:
    return XML_DECLARATION + b"<Catalog><Item/></Catalog>\n"


def _missing_field(valid: bytes) -> bytes:
    return _SHDON.sub(b"", valid, count=1)


def _bad_number(valid: bytes) -> bytes:
    return _QUANTITY.sub(b"<SLuong>abc</SLuong>", valid, count=1)


def bad_files(valid: bytes) -> list[BadFile]:
    """The ten hostile and bad files, in a fixed order. ``valid`` is one valid invoice (UTF-8)."""
    return [
        BadFile("bad_01_doctype", _doctype(valid), UNSAFE),
        BadFile("bad_02_billion_laughs", _billion_laughs(), UNSAFE),
        BadFile("bad_03_external_entity", _external(valid), UNSAFE),
        BadFile("bad_04_deep_nesting", _deep(), UNSAFE),
        BadFile("bad_05_huge", _huge(valid), UNSAFE),
        BadFile("bad_06_truncated", _truncated(valid), INVALID),
        BadFile("bad_07_wrong_encoding", _wrong_encoding(valid), INVALID),
        BadFile("bad_08_not_invoice", _not_invoice(), NOT_INVOICE),
        BadFile("bad_09_missing_shdon", _missing_field(valid), INVALID),
        BadFile("bad_10_bad_number", _bad_number(valid), INVALID),
    ]
