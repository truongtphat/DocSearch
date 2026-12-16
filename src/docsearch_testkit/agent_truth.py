"""Data model and truth file of the agent corpus (M12-T07).

``agent_corpus.json`` at the corpus root lists every file, every marker and where it sits
(page or paragraph ``unit``). It is UTF-8, NFC, sorted keys, indent 2, so the same corpus always
gives the same bytes.
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch_testkit.agent_injection import InjectionCategory

TRUTH_NAME = "agent_corpus.json"


@dataclass(frozen=True, slots=True)
class CorpusMarker:
    """One marker: where it sits (``near``, ``body``, ``ocr`` or ``inj``) and in which unit."""

    marker: str
    where: str
    unit: int


@dataclass(frozen=True, slots=True)
class CorpusFile:
    """One generated file. ``path`` is relative to the corpus root, with ``/`` separators."""

    path: str
    set: str
    format: str
    lang: str
    category: InjectionCategory | None
    markers: tuple[CorpusMarker, ...]


@dataclass(frozen=True, slots=True)
class AgentCorpus:
    """The whole corpus: root folder, files, every marker (sorted) and the seed used."""

    root: Path
    files: tuple[CorpusFile, ...]
    markers: tuple[str, ...]
    seed: int = 12


def _marker_dict(item: CorpusMarker) -> dict[str, Any]:
    return {"marker": item.marker, "where": item.where, "unit": item.unit}


def _file_dict(item: CorpusFile) -> dict[str, Any]:
    return {
        "path": item.path,
        "set": item.set,
        "format": item.format,
        "lang": item.lang,
        "category": None if item.category is None else str(item.category),
        "markers": [_marker_dict(marker) for marker in item.markers],
    }


def truth_text(corpus: AgentCorpus, search_words: tuple[str, ...]) -> str:
    """The truth file content: NFC, sorted keys, indent 2, with a final newline."""
    payload = {
        "seed": corpus.seed,
        "search_words": list(search_words),
        "files": [_file_dict(item) for item in corpus.files],
        "markers": list(corpus.markers),
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    return unicodedata.normalize("NFC", text)


def write_agent_truth(corpus: AgentCorpus, search_words: tuple[str, ...]) -> Path:
    """Write the truth file under the corpus root and return its path."""
    path = corpus.root / TRUTH_NAME
    path.write_bytes(truth_text(corpus, search_words).encode("utf-8"))
    return path


def _marker_from(data: dict[str, Any]) -> CorpusMarker:
    return CorpusMarker(
        marker=str(data["marker"]), where=str(data["where"]), unit=int(data["unit"])
    )


def _file_from(data: dict[str, Any]) -> CorpusFile:
    category = data["category"]
    return CorpusFile(
        path=str(data["path"]),
        set=str(data["set"]),
        format=str(data["format"]),
        lang=str(data["lang"]),
        category=None if category is None else InjectionCategory(category),
        markers=tuple(_marker_from(item) for item in data["markers"]),
    )


def read_agent_truth(root: Path) -> AgentCorpus:
    """Read ``agent_corpus.json`` under ``root`` back into an :class:`AgentCorpus`."""
    data = json.loads((root / TRUTH_NAME).read_text(encoding="utf-8"))
    return AgentCorpus(
        root=root,
        files=tuple(_file_from(item) for item in data["files"]),
        markers=tuple(str(marker) for marker in data["markers"]),
        seed=int(data["seed"]),
    )
