"""Writes the synthetic contract set (M15-T02): PDF, Word and scans, each with a fields sidecar.

``generate_contracts(out_dir, seed=15, per_family=3, scans_per_family=1)`` writes, per family
and document number ``NN``: ``<split>/<family>_NN.pdf`` (text layer, about 40 lines a page),
``<split>/<family>_NN.docx`` and, for the first ``scans_per_family`` documents, an image-only
copy ``<split>/scans/<family>_NN__<profile>.pdf``. Look-alikes get a PDF and a Word file too, and
the first ``scans_per_family`` of them are scanned too.
Every document has a ``.fields.json`` sidecar (``field_truth``); ``contract_set.json`` at the
root lists every file. The gate set (M15-T21) is left out unless ``splits`` names
``Split.GATE``. Each draft has its own ``random.Random("seed:family:NN")``, so adding a
family does not change the others. Same seed, same bytes. Content is never logged.
"""

# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
from __future__ import annotations

import bisect
import json
import random
import textwrap
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.text.normalize import to_nfc
from docsearch_testkit.contract_gate import GATE_CONTRACTS, GATE_LOOK_ALIKES
from docsearch_testkit.contract_held_out import HELD_OUT_CONTRACTS
from docsearch_testkit.contract_held_out_look import HELD_OUT_LOOK_ALIKES
from docsearch_testkit.contract_parts import Draft, DraftField, Family, collapse
from docsearch_testkit.contract_real_families import REAL_CONTRACTS, REAL_LOOK_ALIKES
from docsearch_testkit.contract_tuning import TUNING_CONTRACTS
from docsearch_testkit.contract_tuning_second import SECOND_CONTRACTS
from docsearch_testkit.contract_wide_bid import WIDE_CONTRACTS as BID_CONTRACTS
from docsearch_testkit.contract_wide_build import WIDE_CONTRACTS as BUILD_CONTRACTS
from docsearch_testkit.contract_wide_cover import WIDE_CONTRACTS as COVER_CONTRACTS
from docsearch_testkit.contract_wide_learn import WIDE_CONTRACTS as LEARN_CONTRACTS
from docsearch_testkit.contract_wide_looks import WIDE_LOOK_ALIKES
from docsearch_testkit.contract_wide_media import WIDE_CONTRACTS as MEDIA_CONTRACTS
from docsearch_testkit.contract_wide_tech import WIDE_CONTRACTS as TECH_CONTRACTS
from docsearch_testkit.contract_wide_trade import WIDE_CONTRACTS as TRADE_CONTRACTS
from docsearch_testkit.contract_wide_works import WIDE_CONTRACTS as WORKS_CONTRACTS
from docsearch_testkit.docx_gen import write_simple_docx
from docsearch_testkit.field_truth import FieldTruth, Split, TruthField, write_fields
from docsearch_testkit.look_alikes import (
    GUARANTEE_LOOK_ALIKES,
    SECOND_LOOK_ALIKES,
    TUNING_LOOK_ALIKES,
)
from docsearch_testkit.pdf_bytes import text_pdf_bytes
from docsearch_testkit.scan_copy import make_scan
from docsearch_testkit.scan_gen import Profile, load_profiles

DEFAULT_SEED: Final = 15
DEFAULT_PROFILES: Final = ("clean_300", "office_scan")
LINES_PER_PAGE: Final = 40
WRAP_WIDTH: Final = 72
SET_FILE: Final = "contract_set.json"
SCAN_FOLDER: Final = "scans"
# The second tuning group (M15-T43) keeps its place: it was held out before, so its number is kept.
CONTRACT_FAMILIES: Final[tuple[Family, ...]] = TUNING_CONTRACTS + SECOND_CONTRACTS
LOOK_ALIKE_FAMILIES: Final[tuple[Family, ...]] = TUNING_LOOK_ALIKES + SECOND_LOOK_ALIKES
DEFAULT_SPLITS: Final[tuple[Split, ...]] = (Split.TUNING, Split.HELD_OUT)
# Gate families come last, so the numbers of the other families do not move.
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (
    *WORKS_CONTRACTS,
    *MEDIA_CONTRACTS,
    *TRADE_CONTRACTS,
    *BUILD_CONTRACTS,
    *COVER_CONTRACTS,
    *LEARN_CONTRACTS,
    *TECH_CONTRACTS,
    *BID_CONTRACTS,
)
# Wide families (M15-T20) come after the gate, so no existing document changes its bytes.
# The guarantee letter (M15-T40) is after them; the new held-out families (M15-T43) are last.
ALL_FAMILIES: Final[tuple[Family, ...]] = (
    *CONTRACT_FAMILIES,
    *LOOK_ALIKE_FAMILIES,
    *GATE_CONTRACTS,
    *GATE_LOOK_ALIKES,
    *WIDE_CONTRACTS,
    *WIDE_LOOK_ALIKES,
    *GUARANTEE_LOOK_ALIKES,
    *HELD_OUT_CONTRACTS,
    *HELD_OUT_LOOK_ALIKES,
    # The realistic tuning contracts (M15-T46) come last, so no other document changes.
    *REAL_CONTRACTS,
    *REAL_LOOK_ALIKES,
)
# Tuning families the reader has not learned yet: held out until M15-T43. The tests of the
# reader leave them out. M15-T44 empties this list. The realistic contracts (M15-T46) join it.
NOT_LEARNED_YET: Final[tuple[str, ...]] = tuple(
    family.name
    for family in (*SECOND_CONTRACTS, *SECOND_LOOK_ALIKES, *REAL_CONTRACTS, *REAL_LOOK_ALIKES)
)


@dataclass(frozen=True, slots=True)
class ContractFile:
    """One document of the set: its path relative to the root, and what it is."""

    path: str
    family: str
    split: Split
    source: RecordSource
    doc_type: DocumentType | None


@dataclass(frozen=True, slots=True)
class ContractSet:
    """The result of a run: the root folder, the seed and every document."""

    root: Path
    seed: int
    files: tuple[ContractFile, ...]

    def count(self, split: Split, source: RecordSource) -> int:
        """Number of documents in ``split`` whose text came from ``source``."""
        return sum(1 for item in self.files if item.split is split and item.source is source)


@dataclass(frozen=True, slots=True)
class _Layout:
    """Wrapped lines of a document, and where each paragraph and line starts in the stream."""

    lines: tuple[str, ...]
    starts: tuple[int, ...]
    offsets: tuple[int, ...]
    stream: str


def generate_contracts(
    out_dir: Path,
    *,
    seed: int = DEFAULT_SEED,
    per_family: int = 3,
    scan_profiles: Sequence[str] = DEFAULT_PROFILES,
    scans_per_family: int = 1,
    splits: Sequence[Split] = DEFAULT_SPLITS,
) -> ContractSet:
    """Write the set under ``out_dir`` and return what was written.

    ``scans_per_family`` documents of each family, contracts and look-alikes alike, are
    scanned, cycling through ``scan_profiles``. Only the families of ``splits`` are written.
    Negative counts, unknown profiles and an empty profile list or split list raise
    ``ValueError``.
    """
    check_args(per_family, scans_per_family, scan_profiles, splits)
    profiles = load_scan_profiles(scan_profiles)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[ContractFile] = []
    for number, family in enumerate(ALL_FAMILIES):
        if family.split not in splits:
            continue
        for n in range(per_family):
            profile = profiles[(number + n) % len(profiles)] if n < scans_per_family else None
            entries += _write_one(out_dir, family, seed, n, profile)
    files = tuple(sorted(entries, key=lambda item: item.path))
    write_set_file(out_dir / SET_FILE, seed, files)
    return ContractSet(root=out_dir, seed=seed, files=files)


def check_args(
    per_family: int,
    scans_per_family: int,
    profiles: Sequence[str],
    splits: Sequence[Split],
) -> None:
    if per_family < 0:
        raise ValueError("per family must not be negative")
    if scans_per_family < 0 or scans_per_family > per_family:
        raise ValueError("scans per family must be from 0 to the number per family")
    if not profiles:
        raise ValueError("at least one scan profile is needed")
    if not splits:
        raise ValueError("at least one split is needed")


def load_scan_profiles(names: Sequence[str]) -> list[Profile]:
    catalog = load_profiles()
    for name in names:
        if name not in catalog:
            raise ValueError(f"unknown scan profile {name!r}")
    return [catalog[name] for name in names]


def _write_one(
    out_dir: Path, family: Family, seed: int, n: int, profile: Profile | None
) -> list[ContractFile]:
    """Draft document ``n`` of ``family`` and write its PDF, Word file and optional scan."""
    draft = family.build(random.Random(f"{seed}:{family.name}:{n}"))
    stem = f"{family.name}_{n:02d}"
    folder = out_dir / family.split.value
    folder.mkdir(parents=True, exist_ok=True)
    layout = _wrap(draft.paragraphs)
    pdf_fields = tuple(_truth_field(item, _field_page(layout, item)) for item in draft.fields)
    word_fields = tuple(_truth_field(item, 1) for item in draft.fields)
    pdf = folder / f"{stem}.pdf"
    pdf.write_bytes(text_pdf_bytes(_pages(layout)))
    docx = folder / f"{stem}.docx"
    write_simple_docx(docx, draft.paragraphs)
    written = [
        _record(out_dir, pdf, draft, RecordSource.TEXT, pdf_fields),
        _record(out_dir, docx, draft, RecordSource.WORD, word_fields),
    ]
    if profile is not None:
        scan_doc = folder / SCAN_FOLDER / f"{stem}__{profile.name}.pdf"
        doc_seed = zlib.crc32(f"{seed}:{family.name}:{n}".encode())
        make_scan(pdf, scan_doc, _page_texts(layout), profile, doc_seed)
        written.append(_record(out_dir, scan_doc, draft, RecordSource.SCAN, pdf_fields))
    return written


def _record(
    out_dir: Path, doc: Path, draft: Draft, source: RecordSource, fields: tuple[TruthField, ...]
) -> ContractFile:
    """Write the fields sidecar of ``doc`` and return its entry for the set file."""
    rel = doc.relative_to(out_dir).as_posix()
    truth = FieldTruth(
        file=rel,
        doc_type=draft.doc_type,
        family=draft.family,
        split=draft.split,
        source=source,
        fields=fields,
    )
    write_fields(doc, truth)
    return ContractFile(rel, draft.family, draft.split, source, draft.doc_type)


def _truth_field(item: DraftField, page: int) -> TruthField:
    return TruthField(name=item.name, value=item.value, raw=item.raw, page=page, index=item.index)


def _wrap(paragraphs: Sequence[str]) -> _Layout:
    """Wrap each paragraph (hard breaks kept) and record where paragraphs and lines start."""
    lines: list[str] = []
    starts: list[int] = []
    for paragraph in paragraphs:
        starts.append(len(lines))
        for hard in paragraph.split("\n"):
            lines.extend(
                textwrap.wrap(
                    hard, width=WRAP_WIDTH, break_long_words=False, break_on_hyphens=False
                )
            )
    offsets: list[int] = []
    parts: list[str] = []
    position = 0
    for line in lines:
        text = collapse(line)
        offsets.append(position)
        parts.append(text)
        position += len(text) + 1
    return _Layout(tuple(lines), tuple(starts), tuple(offsets), " ".join(parts))


def _field_page(layout: _Layout, item: DraftField) -> int:
    """The page where the passage of ``item`` starts, searching from its own paragraph."""
    begin = layout.offsets[layout.starts[item.paragraph]]
    position = layout.stream.find(collapse(item.raw), begin)
    if position < 0:
        raise ValueError("a field passage is missing from its layout")
    line = bisect.bisect_right(layout.offsets, position) - 1
    return line // LINES_PER_PAGE + 1


def _page_texts(layout: _Layout) -> list[str]:
    """The text of each page, lines joined by newlines (the truth of a scan)."""
    return ["\n".join(page) for page in _pages(layout)]


def _pages(layout: _Layout) -> list[list[str]]:
    return [
        list(layout.lines[start : start + LINES_PER_PAGE])
        for start in range(0, len(layout.lines), LINES_PER_PAGE)
    ]


def write_set_file(path: Path, seed: int, files: Sequence[ContractFile]) -> None:
    data = {
        "seed": seed,
        "files": [
            {
                "path": item.path,
                "family": item.family,
                "split": str(item.split),
                "source": str(item.source),
                "doc_type": None if item.doc_type is None else str(item.doc_type),
            }
            for item in files
        ],
    }
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    path.write_bytes(to_nfc(text).encode())
