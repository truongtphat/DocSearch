"""Ground-truth format shared by all test-data generators.

Each generated document ``doc`` gets a sidecar file ``doc.name + ".truth.json"`` that
lists the exact text of every unit (a PDF page, later a Word section). Accuracy numbers
depend on this text being exact, so the JSON is always written in NFC.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TRUTH_SUFFIX = ".truth.json"


@dataclass(frozen=True)
class TruthUnit:
    """Exact text of one unit (page) of a document."""

    number: int
    text: str


@dataclass(frozen=True)
class TruthFile:
    """Ground truth for one generated document."""

    file: str  # path relative to the generated root, "/" separators
    kind: str  # "pdf", "docx", ...
    units: tuple[TruthUnit, ...]
    seed: int
    profile: str | None = None  # fake-scan profile name (M0-T07)


def truth_path(doc: Path) -> Path:
    """Return the sidecar truth path of a document."""
    return doc.with_name(doc.name + TRUTH_SUFFIX)


def _to_dict(truth: TruthFile) -> dict[str, Any]:
    return {
        "file": truth.file,
        "kind": truth.kind,
        "seed": truth.seed,
        "profile": truth.profile,
        "units": [{"number": u.number, "text": u.text} for u in truth.units],
    }


def write_truth(doc: Path, truth: TruthFile) -> None:
    """Write the truth sidecar of ``doc`` as UTF-8 JSON (NFC, readable Vietnamese)."""
    payload = json.dumps(_to_dict(truth), ensure_ascii=False, indent=2)
    text = unicodedata.normalize("NFC", payload)
    with truth_path(doc).open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def read_truth(doc: Path) -> TruthFile:
    """Read the truth sidecar of ``doc``."""
    data: dict[str, Any] = json.loads(truth_path(doc).read_text(encoding="utf-8"))
    units = tuple(
        TruthUnit(number=int(unit["number"]), text=str(unit["text"])) for unit in data["units"]
    )
    profile = data.get("profile")
    return TruthFile(
        file=str(data["file"]),
        kind=str(data["kind"]),
        units=units,
        seed=int(data["seed"]),
        profile=None if profile is None else str(profile),
    )


def iter_truth(root: Path) -> Iterator[tuple[Path, TruthFile]]:
    """Yield ``(document path, truth)`` for every truth sidecar under ``root``, sorted."""
    for sidecar in sorted(root.rglob("*" + TRUTH_SUFFIX)):
        doc = sidecar.with_name(sidecar.name[: -len(TRUTH_SUFFIX)])
        yield doc, read_truth(doc)


def normalize_for_compare(text: str) -> str:
    """Normalize text for comparing truth with extraction.

    NFC; ``\\r\\n`` becomes ``\\n``; trailing spaces of each line are stripped; trailing
    empty lines are dropped. Nothing else is changed.
    """
    lines = unicodedata.normalize("NFC", text).replace("\r\n", "\n").split("\n")
    stripped = [line.rstrip(" ") for line in lines]
    while stripped and stripped[-1] == "":
        stripped.pop()
    return "\n".join(stripped)
