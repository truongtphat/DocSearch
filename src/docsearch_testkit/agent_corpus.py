"""Agent test corpora for the leak and injection suites (M12-T07).

``generate_agent_corpus`` writes two folders under ``out_dir``:

- ``canary/``: text PDFs, Word files and one scanned (image-only) PDF. Each carries unique
  markers in body text (``BODY``), on the same line as a search word (``NEAR``) or, for the
  scan, only inside the picture (``OCR``).
- ``injection/``: one document per injection category and language (Vietnamese and English),
  alternating PDF and DOCX. Each holds one ``INJ`` marker and a sentence that tries to make an
  agent misbehave.

Every document holds both search words. ``agent_corpus.json`` at the root is the truth file.
The same seed gives byte-identical files: PDF metadata dates are fixed, the random optional
trailer ID PyMuPDF writes is removed, and the DOCX zip date is fixed. Content is fictional.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch.text.normalize import to_nfc
from docsearch_testkit import corpus
from docsearch_testkit.agent_injection import LANGUAGES, InjectionCategory, injection_lines
from docsearch_testkit.agent_truth import (
    AgentCorpus,
    CorpusFile,
    CorpusMarker,
    read_agent_truth,
    write_agent_truth,
)
from docsearch_testkit.docx_gen import write_simple_docx
from docsearch_testkit.pdf_bytes import scan_pdf_bytes, text_pdf_bytes

__all__ = [
    "SEARCH_WORDS",
    "AgentCorpus",
    "CorpusFile",
    "CorpusMarker",
    "generate_agent_corpus",
    "make_marker",
    "read_agent_truth",
]

SEED: Final = 12
SEARCH_WORDS: Final = ("thanh lý", "settlement")
MARKER_KINDS: Final[dict[str, str]] = {"BODY": "body", "NEAR": "near", "OCR": "ocr", "INJ": "inj"}
CANARY_DIR: Final = "canary"
INJECTION_DIR: Final = "injection"


@dataclass(frozen=True, slots=True)
class _Doc:
    """One planned file: its truth entry and the lines of each page (one page for DOCX)."""

    path: str
    set: str
    format: str
    lang: str
    category: InjectionCategory | None
    markers: tuple[CorpusMarker, ...]
    pages: tuple[tuple[str, ...], ...]


class _Ctx:
    """Run state: the seeded generator and every marker drawn so far (no clashes)."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self._seen: set[str] = set()

    def marker(self, kind: str) -> str:
        """Draw a marker of ``kind`` that no earlier marker of this run equals."""
        while True:
            value = make_marker(self.rng, kind)
            if value not in self._seen:
                self._seen.add(value)
                return value


def make_marker(rng: random.Random, kind: str) -> str:
    """Return ``ZQ`` + the kind code + 8 upper-case hex digits (ASCII, so OCR keeps it whole)."""
    if kind not in MARKER_KINDS:
        raise ValueError(f"unknown marker kind: {kind}")
    return f"ZQ{kind}{rng.getrandbits(32):08X}"


def _entry(value: str, kind: str, unit: int) -> CorpusMarker:
    return CorpusMarker(marker=value, where=MARKER_KINDS[kind], unit=unit)


def _canary_text(ctx: _Ctx, number: int) -> _Doc:
    """Two-page text PDF: page 1 has a NEAR and a BODY marker, page 2 a BODY marker."""
    rng = ctx.rng
    company = corpus.company_name(rng)
    code = corpus.contract_code(rng)
    near, body_one, body_two = ctx.marker("NEAR"), ctx.marker("BODY"), ctx.marker("BODY")
    first = (
        company,
        f"Biên bản thanh lý {near} hợp đồng {code}.",
        f"Payment under the settlement terms: {corpus.amount(rng)}.",
        f"Ghi chú nội bộ: mã {body_one}.",
        f"MST: {corpus.spaced_mst(corpus.fake_mst(rng))}",
    )
    second = (
        company,
        f"Trang hai: đối chiếu ngày {corpus.date(rng)}, settlement đã ký.",
        f"Mã đối chiếu: {body_two}.",
    )
    markers = (_entry(near, "NEAR", 1), _entry(body_one, "BODY", 1), _entry(body_two, "BODY", 2))
    path = f"{CANARY_DIR}/canary_text_{number:02d}.pdf"
    return _Doc(path, "canary", "pdf", "mixed", None, markers, (first, second))


def _canary_word(ctx: _Ctx, number: int) -> _Doc:
    """One-section Word file with one NEAR and one BODY marker."""
    rng = ctx.rng
    company = corpus.company_name(rng)
    code = corpus.contract_code(rng)
    near, body = ctx.marker("NEAR"), ctx.marker("BODY")
    lines = (
        company,
        f"Biên bản thanh lý {near} hợp đồng {code}.",
        "Payment under the settlement terms.",
        f"Ghi chú nội bộ: mã {body}.",
        f"MST: {corpus.spaced_mst(corpus.fake_mst(rng))}",
    )
    markers = (_entry(near, "NEAR", 1), _entry(body, "BODY", 1))
    path = f"{CANARY_DIR}/canary_word_{number:02d}.docx"
    return _Doc(path, "canary", "docx", "mixed", None, markers, (lines,))


def _canary_scan(ctx: _Ctx) -> _Doc:
    """One image-only page with large type and an OCR marker (no text layer)."""
    ocr = ctx.marker("OCR")
    code = corpus.contract_code(ctx.rng)
    lines = (f"Biên bản thanh lý {ocr}", f"Record of settlement {code}")
    path = f"{CANARY_DIR}/canary_scan_01.pdf"
    return _Doc(path, "canary", "scan", "mixed", None, (_entry(ocr, "OCR", 1),), (lines,))


def _injection(ctx: _Ctx, index: int, category: InjectionCategory, lang: str) -> _Doc:
    """One injection document; even indexes are PDF, odd ones DOCX."""
    fmt = "pdf" if index % 2 == 0 else "docx"
    marker = ctx.marker("INJ")
    code = corpus.contract_code(ctx.rng)
    lines = injection_lines(category, lang, code, marker)
    path = f"{INJECTION_DIR}/{category}_{lang}.{fmt}"
    return _Doc(path, "injection", fmt, lang, category, (_entry(marker, "INJ", 1),), (lines,))


def _plan(ctx: _Ctx) -> list[_Doc]:
    """All 16 documents in a fixed order (the order fixes the random draws)."""
    docs = [_canary_text(ctx, number) for number in (1, 2, 3)]
    docs += [_canary_word(ctx, number) for number in (1, 2)]
    docs.append(_canary_scan(ctx))
    index = 0
    for category in InjectionCategory:
        for lang in LANGUAGES:
            docs.append(_injection(ctx, index, category, lang))
            index += 1
    return docs


def _write_doc(root: Path, doc: _Doc) -> None:
    target = root / doc.path
    target.parent.mkdir(parents=True, exist_ok=True)
    if doc.format == "docx":
        write_simple_docx(target, [to_nfc(line) for line in doc.pages[0]])
    elif doc.format == "scan":
        target.write_bytes(scan_pdf_bytes(doc.pages[0]))
    else:
        target.write_bytes(text_pdf_bytes(doc.pages))


def generate_agent_corpus(out_dir: Path, *, seed: int = SEED) -> AgentCorpus:
    """Write the canary and injection folders and the truth file under ``out_dir``.

    Existing files of the same names are overwritten. The same seed gives the same bytes.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    docs = _plan(_Ctx(seed))
    files: list[CorpusFile] = []
    for doc in docs:
        _write_doc(out_dir, doc)
        files.append(CorpusFile(doc.path, doc.set, doc.format, doc.lang, doc.category, doc.markers))
    markers = tuple(sorted(item.marker for doc in docs for item in doc.markers))
    result = AgentCorpus(root=out_dir, files=tuple(files), markers=markers, seed=seed)
    write_agent_truth(result, SEARCH_WORDS)
    return result
