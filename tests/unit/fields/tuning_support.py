"""Shared test helpers for the field readers (M15-T04): tuning documents and OCR-like noise.

``tuning_documents`` reads the tuning folder of a generated contract set only: the held-out
folder is never opened. ``ocr_noise`` imitates OCR errors in the letters of the text; ``page_noise``
adds scan-like lines at the top of page 1 (specks, a short line, a misread national header, and
for some seeds enough short lines to push the title below line 15). Both are deterministic.
Nothing here prints document text.
"""

from __future__ import annotations

import random
import unicodedata
from collections.abc import Iterator
from functools import lru_cache
from itertools import islice
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors.docx import DocxExtractor
from docsearch.extractors.pdf import PdfExtractor
from docsearch.fields.base import DocumentText, PageText
from docsearch.text.normalize import to_nfc
from docsearch_testkit.contract_gen import NOT_LEARNED_YET
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields

# Only the first two pages are read by the readers, so only those are extracted here.
PAGES_READ: Final = 2
_WORD_SOURCES: Final = (RecordSource.TEXT, RecordSource.WORD)
_ACCENT_RATE: Final = 0.15
_CONFUSION_RATE: Final = 0.03
_HEADER_CONFUSION_RATE: Final = 0.25
_JOIN_RATE: Final = 0.01
_SPLIT_RATE: Final = 0.01
_SPLIT_MIN_LENGTH: Final = 6
# OCR confusions for lower-case letters and for capitals (O to 0, I to l, S to 5, B to 8).
_CONFUSIONS: Final = {
    "o": "0",
    "l": "1",
    "i": "l",
    "s": "5",
    "m": "rn",
    "O": "0",
    "I": "l",
    "S": "5",
    "B": "8",
}
_MARK_CATEGORY: Final = "Mn"
_SPECKS: Final = (".", "|", "- 1 -", "~")
_SHORT_LINES: Final = ("Bản sao", "Ghi chú nhanh", "Kính gửi")
_HEADER: Final = ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc")
_PUSH_LINES: Final = 12


def _extracted_pages(doc: Path, source: RecordSource) -> list[ExtractedPage]:
    """Pages of a PDF or Word file through the product extractors."""
    if source is RecordSource.WORD:
        return list(islice(DocxExtractor().iter_pages(doc), PAGES_READ))
    return list(islice(PdfExtractor().iter_pages(doc), PAGES_READ))


@lru_cache(maxsize=2048)
def page_texts(doc: Path, source: RecordSource) -> tuple[PageText, ...]:
    """The first pages of a generated file. Kept: a test module reads the same files many times,
    and nothing changes them after they are generated."""
    pages = _extracted_pages(doc, source)
    return tuple(PageText(number=page.number, text=to_nfc(page.text or "")) for page in pages)


def tuning_documents(root: Path) -> Iterator[tuple[FieldTruth, DocumentText]]:
    """Yield ``(truth, text)`` for every tuning PDF and Word file under ``root``.

    ``root`` is a generated contract set. Only the tuning folder is read, and only files whose
    text came from the text layer or from Word (scans are not read here). The families the reader
    has not learned yet are left out.
    """
    for doc, truth in iter_fields(root / Split.TUNING.value):
        if truth.split is not Split.TUNING or truth.source not in _WORD_SOURCES:
            continue
        if truth.family in NOT_LEARNED_YET:
            continue
        pages = page_texts(doc, truth.source)
        yield truth, DocumentText(source=truth.source, pages=pages)


def _strip_accents(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word)
    kept = "".join(ch for ch in decomposed if unicodedata.category(ch) != _MARK_CATEGORY)
    return unicodedata.normalize("NFC", kept).replace("đ", "d").replace("Đ", "D")


def _confuse(word: str, rng: random.Random, rate: float) -> str:
    out: list[str] = []
    for ch in word:
        replacement = _CONFUSIONS.get(ch)
        if replacement is not None and rng.random() < rate:
            out.append(replacement)
        else:
            out.append(ch)
    return "".join(out)


def _noisy_words(words: list[str], rng: random.Random) -> list[str]:
    """Each word may lose its accents, take confusions, join the one before or split in two."""
    out: list[str] = []
    for raw in words:
        word = _strip_accents(raw) if rng.random() < _ACCENT_RATE else raw
        word = _confuse(word, rng, _CONFUSION_RATE)
        if out and rng.random() < _JOIN_RATE:
            out[-1] = out[-1] + word
        elif len(word) >= _SPLIT_MIN_LENGTH and rng.random() < _SPLIT_RATE:
            cut = len(word) // 2
            out += [word[:cut], word[cut:]]
        else:
            out.append(word)
    return out


def ocr_noise(text: str, seed: int) -> str:
    """A deterministic imitation of OCR errors in the letters: the same text and seed, same result.

    About 15 % of words lose their accents, about 3 % of letters take an OCR confusion (o to 0,
    l to 1, i to l, s to 5, m to rn, and the capitals O, I, S, B to 0, l, 5, 8), and a few words
    are joined or split. Line breaks are kept.
    """
    rng = random.Random(seed)
    lines = [
        " ".join(_noisy_words(line.split(" "), rng)) if line else line for line in text.split("\n")
    ]
    return "\n".join(lines)


def page_noise(text: str, seed: int) -> str:
    """Scan-like lines put above the text of page 1, as a scanner and OCR leave them.

    One to three specks (a full stop, a bar, a page number, a tilde), a short mixed-case line, a
    national header with several wrong letters, and for even seeds enough short lines to push the
    title below line 15.
    """
    rng = random.Random(f"page:{seed}")
    lead = [rng.choice(_SPECKS) for _ in range(rng.randint(1, 3))]
    lead.append(rng.choice(_SHORT_LINES))
    lead += [_confuse(line, rng, _HEADER_CONFUSION_RATE) for line in _HEADER]
    if seed % 2 == 0:
        lead += ["-" * 3] * _PUSH_LINES
    return "\n".join([*lead, text])
