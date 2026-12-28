"""Repairs of values read from a scan (M15-T40): OCR letters, contract numbers, fixed phrases.

A scan is read by OCR, so its letters and spaces can be wrong. Each repair changes the value
only; the raw passage stays as the scan has it, and the repaired value gets the doubt
``ocr_letter``, so it is never ``sure``. Text and Word values are never repaired here. Pure, no I/O.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.fields.finders import Found
from docsearch.fields.matching import fold
from docsearch.text.normalize import to_nfc

# OCR reads the capital letter Đ as D: "HĐMB" comes out "HDMB" on a scan. Only on scans.
_OCR_HD_RE: Final = re.compile(r"\bHD(?=[A-Z.\-])")
OCR_LETTER: Final = "ocr_letter"  # doubt: a letter of the value was read as another letter
# A number that OCR split at spaces: one to three more pieces after the first (see joined_number).
_MAX_PIECES_AFTER: Final = 3
_PIECE_MARKS: Final = frozenset("./-")
_YEAR_RE: Final = re.compile(r"\d{4}")
# A date ("05/03/2026") or a month ("03/2026").
_DATE_PIECE_RE: Final = re.compile(r"(?:\d{1,2}[/.\-])?\d{1,2}[/.\-]\d{2,4}")
# Letters that OCR reads for digits, and the digit they stand for (applied to folded text).
_NUMBER_KEY_MAP: Final = str.maketrans({"i": "1", "l": "1", "o": "0"})


def _is_piece(piece: str) -> bool:
    """A piece made only of capitals, digits and the marks ``.``, ``/`` and ``-``."""
    return all(ch.isupper() or ch.isdigit() or ch in _PIECE_MARKS for ch in piece)


def _is_word(piece: str) -> bool:
    """A piece of letters only, such as "TRANG": a word after the number, no part of it."""
    return piece.isalpha()


def _year_or_date(piece: str) -> bool:
    return _YEAR_RE.fullmatch(piece) is not None or _DATE_PIECE_RE.fullmatch(piece) is not None


def joined_number(raw: str) -> str | None:
    """The number of a scan passage split at spaces by OCR, joined; None when it is not split.

    The first piece is the number and one to three more pieces of capitals, digits and ``. / -``
    follow it. A word in capitals, or a year, a month or a date (also one split at its marks), is
    no part of the number: nothing is joined.
    """
    pieces = raw.split()
    if not 2 <= len(pieces) <= 1 + _MAX_PIECES_AFTER or not all(map(_is_piece, pieces)):
        return None
    if any(map(_is_word, pieces[1:])) or _year_or_date(".".join(pieces[1:])):
        return None
    return "".join(pieces)


def repaired_number(raw: str) -> str:
    """The value of a contract number read from a scan: its pieces joined, "HD" read as "HĐ"."""
    joined = joined_number(raw)
    return _OCR_HD_RE.sub("HĐ", raw if joined is None else joined)


def number_key(value: str) -> str:
    """A key to compare two mentions of a number: folded, no spaces, I and l as 1, O as 0."""
    return fold(value).replace(" ", "").translate(_NUMBER_KEY_MAP)


def repair_number(found: Found, source: RecordSource) -> Found:
    """On a scan, a number is repaired (see ``repaired_number``); the value gets ``ocr_letter``.

    The raw passage stays as the scan has it. Text and Word are read as written.
    """
    if source is not RecordSource.SCAN:
        return found
    value = repaired_number(found.raw)
    if value == found.raw:
        return found
    return replace(found, value=value, doubts=(*found.doubts, OCR_LETTER))


# Fixed phrases of two or more words, with their accents: one common reading each (M15-T40).
# Kinds of paper first, then the words of party names. Never a proper name, never one word.
FIXED_PHRASES: Final[tuple[str, ...]] = (
    "hợp đồng",
    "phụ lục",
    "mua bán",
    "dịch vụ",
    "thuê nhà",
    "cho thuê",
    "thuê tài sản",
    "lao động",
    "cung cấp",
    "hàng hóa",
    "thi công",
    "xây dựng",
    "nguyên tắc",
    "chuyển nhượng",
    "nghiệm thu",
    "thanh lý",
    "thỏa thuận",
    "vận chuyển",
    "bảo hiểm",
    "tư vấn",
    "gia công",
    "phân phối",
    "công ty",
    "tổng công ty",
    "cổ phần",
    "trách nhiệm hữu hạn",
    "bệnh viện",
    "đa khoa",
    "dược phẩm",
    "thương mại",
    "sản xuất",
    "đầu tư",
    "tập đoàn",
    "chi nhánh",
    "ngân hàng",
    "việt nam",
    "hợp tác xã",
    "doanh nghiệp",
    "văn phòng",
    "trung tâm",
)
_PHRASES: Final[dict[tuple[str, ...], tuple[str, ...]]] = {
    tuple(fold(word) for word in phrase.split()): tuple(phrase.split()) for phrase in FIXED_PHRASES
}
_MAX_PHRASE_WORDS: Final = max(len(key) for key in _PHRASES)
_WORD_RE: Final = re.compile(r"\w+")


def _phrase_at(words: list[str], index: int) -> tuple[str, ...] | None:
    """The accented words of the longest fixed phrase that starts at ``words[index]``, if any."""
    for size in range(min(_MAX_PHRASE_WORDS, len(words) - index), 1, -1):
        accented = _PHRASES.get(tuple(words[index : index + size]))
        if accented is not None:
            return accented
    return None


def _as_written(original: str, accented: str) -> str:
    """The accented word in the case of the scan's word: capitals, a capital, or lower case."""
    if original.isupper():
        return accented.upper()
    if original[:1].isupper():
        return accented[:1].upper() + accented[1:]
    return accented


def repair_phrases(value: str) -> str:
    """``value`` with the accents of each fixed phrase whose folded words it has, case kept.

    Words that are no phrase, and any word of a proper name, stay as read.
    """
    value = to_nfc(value)  # the folded text has the length of the composed one
    folded = fold(value)
    spans = [match.span() for match in _WORD_RE.finditer(folded)]
    words = [folded[start:end] for start, end in spans]
    out: list[str] = []
    copied = 0
    index = 0
    while index < len(words):
        accented = _phrase_at(words, index)
        if accented is None:
            index += 1
            continue
        for offset, word in enumerate(accented):
            start, end = spans[index + offset]
            out.append(value[copied:start])
            out.append(_as_written(value[start:end], word))
            copied = end
        index += len(accented)
    out.append(value[copied:])
    return "".join(out)


def repair_found(found: Found, source: RecordSource) -> Found:
    """On a scan, a title or a party name gets the accents of its fixed phrases: the value only.

    The raw passage and the span stay. A repaired value gets the doubt ``ocr_letter``.
    """
    if source is not RecordSource.SCAN:
        return found
    value = repair_phrases(str(found.value))
    if value == str(found.value):
        return found
    return replace(found, value=value, doubts=(*found.doubts, OCR_LETTER))
