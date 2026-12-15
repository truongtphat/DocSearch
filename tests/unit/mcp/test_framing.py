"""Line framing: several messages, CRLF, blank lines, oversize lines and the written form."""

from __future__ import annotations

import io

from docsearch.mcp.framing import MAX_MESSAGE_BYTES, Oversize, read_messages, write_message


def _read(data: bytes) -> list[bytes | Oversize]:
    return list(read_messages(io.BytesIO(data)))


def test_two_messages_in_one_stream() -> None:
    assert _read(b'{"a":1}\n{"b":2}\n') == [b'{"a":1}', b'{"b":2}']


def test_crlf_line_endings_lose_the_carriage_return() -> None:
    assert _read(b'{"a":1}\r\n{"b":2}\r\n') == [b'{"a":1}', b'{"b":2}']


def test_blank_lines_are_skipped() -> None:
    assert _read(b'\n\r\n{"a":1}\n\n') == [b'{"a":1}']


def test_last_line_without_newline_is_read() -> None:
    assert _read(b'{"a":1}') == [b'{"a":1}']


def test_oversize_line_is_reported_once_and_the_next_line_is_read() -> None:
    oversize = b"x" * (MAX_MESSAGE_BYTES + 10) + b"\n"
    items = _read(oversize + b'{"next":1}\n')
    assert len(items) == 2
    assert isinstance(items[0], Oversize)
    assert items[1] == b'{"next":1}'


def test_line_of_exactly_the_cap_is_still_read() -> None:
    body = b"y" * MAX_MESSAGE_BYTES
    assert _read(body + b"\n") == [body]


def test_write_message_is_one_utf8_line_and_keeps_vietnamese() -> None:
    sink = io.BytesIO()
    write_message(sink, {"jsonrpc": "2.0", "id": 1, "text": "Hợp đồng\nthuê"})
    data = sink.getvalue()
    assert data.endswith(b"\n")
    assert data.count(b"\n") == 1
    assert "Hợp đồng".encode() in data
    assert b"\\u" not in data
    assert b'"text":"H' in data
