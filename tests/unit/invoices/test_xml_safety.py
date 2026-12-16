"""Hostile XML is refused before parsing; size, nesting and DTD limits (M13-T03)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from docsearch.common.errors import EInvoiceInvalidError, XmlUnsafeError
from docsearch.invoices.xml_safety import (
    MAX_BYTES,
    MAX_DEPTH,
    check_no_dtd,
    parse_safely,
    read_capped,
)

CODE_RE = re.compile(r"^[a-z_]+(:[A-Za-z]+)?$")
PLAIN_DOC = '<?xml version="1.0" encoding="UTF-8"?>\n<HDon><SHDon>1</SHDon></HDon>\n'


def _billion_laughs() -> str:
    entities = ['<!ENTITY lol0 "lol">']
    for level in range(1, 4):
        entities.append(f'<!ENTITY lol{level} "{f"&lol{level - 1};" * 10}">')
    return f"<!DOCTYPE lolz [{''.join(entities)}]>\n<lolz>&lol3;</lolz>\n"


def _nested(depth: int) -> bytes:
    return b"<a>" * depth + b"</a>" * depth


@pytest.mark.parametrize(
    "document",
    [
        '<!DOCTYPE HDon [<!ENTITY note "text">]>\n<HDon/>',
        "<!doctype HDon><HDon/>",
        _billion_laughs(),
        '<!DOCTYPE HDon SYSTEM "external.dtd"><HDon/>',
        '<!ENTITY ext SYSTEM "external.dtd"><HDon/>',
    ],
    ids=["internal_entity", "lowercase", "billion_laughs", "external_dtd", "bare_entity"],
)
def test_dtd_and_entity_declarations_are_refused(document: str) -> None:
    with pytest.raises(XmlUnsafeError) as info:
        check_no_dtd(document.encode("utf-8"))
    assert info.value.message == "dtd"


@pytest.mark.parametrize(
    "encoding",
    ["utf-16", "utf-16-be", "utf-8-sig", "cp1258"],
    ids=["utf16_bom", "utf16_be", "utf8_bom", "cp1258"],
)
def test_doctype_is_refused_in_every_encoding(encoding: str) -> None:
    text = '<?xml version="1.0"?>\n<!DOCTYPE HDon [<!ENTITY e "x">]>\n<HDon/>'
    data = text.encode(encoding)
    with pytest.raises(XmlUnsafeError) as info:
        check_no_dtd(data)
    assert info.value.message == "dtd"


def test_document_without_declarations_passes_the_dtd_check() -> None:
    check_no_dtd(PLAIN_DOC.encode("utf-8"))


def test_read_capped_returns_the_whole_file(tmp_path: Path) -> None:
    path = tmp_path / "small.xml"
    path.write_bytes(PLAIN_DOC.encode("utf-8"))
    assert read_capped(path) == PLAIN_DOC.encode("utf-8")


def test_read_capped_accepts_exactly_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "limit.xml"
    path.write_bytes(b"x" * MAX_BYTES)
    assert len(read_capped(path)) == MAX_BYTES


def test_read_capped_refuses_one_byte_over_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "over.xml"
    path.write_bytes(b"x" * (MAX_BYTES + 1))
    with pytest.raises(XmlUnsafeError) as info:
        read_capped(path)
    assert info.value.message == "too_large"


def test_nesting_at_the_limit_passes() -> None:
    root = parse_safely(_nested(MAX_DEPTH))
    assert root.tag == "a"


def test_nesting_over_the_limit_is_refused() -> None:
    with pytest.raises(XmlUnsafeError) as info:
        parse_safely(_nested(MAX_DEPTH + 1))
    assert info.value.message == "too_deep"


def test_parse_returns_the_root_element() -> None:
    root = parse_safely(PLAIN_DOC.encode("utf-8"))
    assert root.tag == "HDon"
    assert root.find("SHDon") is not None


@pytest.mark.parametrize(
    "data",
    [b"", b"   \n", b"<HDon><SHDon>", b"<HDon></SHDon>", b"\xff\xfe<\x00H\x00"],
    ids=["empty", "blank", "truncated", "mismatched", "bad_utf16"],
)
def test_malformed_xml_is_not_well_formed(data: bytes) -> None:
    with pytest.raises(EInvoiceInvalidError) as info:
        parse_safely(data)
    assert info.value.message == "not_well_formed"


def test_unknown_declared_encoding_is_refused_with_a_code() -> None:
    data = b'<?xml version="1.0" encoding="TTF-8"?>\n<HDon/>'
    with pytest.raises(EInvoiceInvalidError) as info:
        parse_safely(data)
    assert info.value.message == "bad_encoding"


def test_error_messages_are_codes_only() -> None:
    cases = [
        (lambda: check_no_dtd(b"<!DOCTYPE x>"), XmlUnsafeError),
        (lambda: parse_safely(_nested(MAX_DEPTH + 1)), XmlUnsafeError),
        (lambda: parse_safely(b"<HDon>secret text"), EInvoiceInvalidError),
    ]
    for action, error_type in cases:
        with pytest.raises(error_type) as info:
            action()
        assert CODE_RE.fullmatch(info.value.message), info.value.message
        assert "secret" not in str(info.value)
