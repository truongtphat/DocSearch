"""Newline-delimited JSON framing on binary streams (M12-T03).

One message is one line of UTF-8 JSON. A line longer than ``MAX_MESSAGE_BYTES`` is reported once
as :class:`Oversize`; its remaining bytes are read and dropped in chunks, never held whole.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from typing import BinaryIO, Final

MAX_MESSAGE_BYTES: Final = 1_048_576
_CHUNK_BYTES: Final = 65_536
_NEWLINE: Final = b"\n"


class Oversize:
    """Marker for a received line longer than ``MAX_MESSAGE_BYTES``. Its content is discarded."""


def read_messages(stream: BinaryIO) -> Iterator[bytes | Oversize]:
    """One item per non-empty line, without the line ending; stops at end of file."""
    while True:
        line = stream.readline(MAX_MESSAGE_BYTES + 1)
        if not line:
            return
        if len(line) > MAX_MESSAGE_BYTES and not line.endswith(_NEWLINE):
            _drop_rest_of_line(stream)
            yield Oversize()
            continue
        body = _strip_ending(line)
        if body:
            yield body


def encode_message(message: Mapping[str, object]) -> bytes:
    """The UTF-8 line for ``message``, newline included. Raw newlines never occur inside JSON.

    A lone surrogate cannot be encoded as UTF-8; it is written as a backslash escape so that
    one odd character never breaks the stream.
    """
    text = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
    return text.encode("utf-8", errors="backslashreplace") + _NEWLINE


def write_message(stream: BinaryIO, message: Mapping[str, object]) -> None:
    """Write ``message`` as one line and flush the stream."""
    stream.write(encode_message(message))
    stream.flush()


def _drop_rest_of_line(stream: BinaryIO) -> None:
    while True:
        chunk = stream.readline(_CHUNK_BYTES)
        if not chunk or chunk.endswith(_NEWLINE):
            return


def _strip_ending(line: bytes) -> bytes:
    body = line[:-1] if line.endswith(_NEWLINE) else line
    return body[:-1] if body.endswith(b"\r") else body
