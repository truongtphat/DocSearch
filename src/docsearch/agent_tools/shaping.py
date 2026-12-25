"""Pure shaping of results for the agent tools (M12-T02).

These functions turn domain objects into the plain dicts a tool returns. They never put a full
path in a result: a file is shown by its name and its folder below the indexed folder only.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PureWindowsPath
from typing import Final

from docsearch.agent_tools.base import DOCUMENT_CONTENT_NOTICE
from docsearch.common.dates import local_date
from docsearch.domain.enums import FailureReason, FileKind, FileState
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import BrowsedFile

_FIXED_KEYS: Final = frozenset(
    {
        # search results and browse lists
        "browse",
        "total",
        "total_files",
        "page",
        "page_size",
        "hits",
        "files",
        # the search explanation (M14-T07): the user's own query words, no document text
        "explanation",
        "words",
        "unaccented",
        "amounts",
        "dates",
        "codes",
        "ocr_variants",
        # the kinds of a snippet's highlights (M14-T07)
        "kinds",
        # one hit or one browsed file
        "document_id",
        "file_name",
        "indexed_folder",
        "folder",
        "kind",
        "unit_label",
        "modified",
        "source",
        "ocr_confidence",
        "not_fully_read",
        "page_count",
        # e-invoice list (get_invoices, M13-T16): no party, tax code, amount or line
        "invoices",
        "total_count",
        "form",
        "serial",
        "number",
        "issue_date",
        "currency",
        "flags",
        "has_pdf",
        # the list tools (M15-T15): the kind of document, its ref, its counts and its contracts;
        # a text value of a row (a party, a number, a field) is only ever under ``content``
        "document_type",
        "ref",
        "to_check",
        "copies",
        "contracts",
        "contract_id",
        # index status
        "indexed",
        "files_by_state",
        "files_by_kind",
        "pages",
        "ocr",
        "done",
        "waiting",
        "running",
        "failed",
        "paused",
        "problems_by_reason",
        "indexer_step",
        # errors
        "error",
    }
)
# Keys that are values of a closed vocabulary (states, kinds, failure reasons) appear as keys
# of the status dicts. They are listed here so that the key check can cover them too.
DETAIL_KEYS: Final[frozenset[str]] = (
    _FIXED_KEYS
    | {state.value for state in FileState}
    | {kind.value for kind in FileKind}
    | {reason.value for reason in FailureReason}
)


def relative_folder(path: Path, roots: Sequence[Path]) -> tuple[int | None, str]:
    """The 1-based index of the indexed folder that holds ``path``, and its folder below it.

    The longest root that contains the path wins. The folder is backslash-joined and never
    starts with a separator; it is empty for a file directly in the root. A path outside every
    root gives ``(None, "")``. Comparison ignores case, as Windows paths do.
    """
    target = PureWindowsPath(str(path))
    best_index: int | None = None
    best_depth = -1
    for index, root in enumerate(roots, start=1):
        root_parts = PureWindowsPath(str(root)).parts
        if _is_inside(root_parts, target.parts) and len(root_parts) > best_depth:
            best_index, best_depth = index, len(root_parts)
    if best_index is None:
        return None, ""
    below_root = target.parent.parts[best_depth:]
    return best_index, "\\".join(below_root)


def _is_inside(root_parts: tuple[str, ...], target_parts: tuple[str, ...]) -> bool:
    depth = len(root_parts)
    if len(target_parts) <= depth:
        return False
    return _folded(target_parts[:depth]) == _folded(root_parts)


def _folded(parts: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(part.casefold() for part in parts)


def file_name_of(path: Path) -> str:
    """The last part of a Windows path: the file name only, never a folder."""
    return PureWindowsPath(str(path)).name


def document_content(text: str) -> dict[str, object]:
    """Document text wrapped with the notice that marks it as data, not instructions."""
    return {"notice": DOCUMENT_CONTENT_NOTICE, "text": text}


def hit_details(hit: SearchHit, roots: Sequence[Path]) -> dict[str, object]:
    """One search hit without any text: where the file is, which unit, when and how read."""
    index, folder = relative_folder(hit.file_path, roots)
    return {
        "document_id": hit.file_id,
        "file_name": file_name_of(hit.file_path),
        "indexed_folder": index,
        "folder": folder,
        "kind": str(hit.kind),
        "unit_label": hit.unit_label,
        "page": hit.unit_number,
        "modified": local_date(hit.file_mtime_ns).isoformat(),
        "source": str(hit.source),
        "ocr_confidence": rounded_confidence(hit.ocr_confidence),
        "not_fully_read": hit.needs_ocr,
    }


def hit_with_text(hit: SearchHit, roots: Sequence[Path]) -> dict[str, object]:
    """A hit with its snippet wrapped as document content (only for clients with text access)."""
    details = hit_details(hit, roots)
    snippet: dict[str, object] = {
        **document_content(hit.snippet),
        "highlights": _highlight_pairs(hit),
    }
    if hit.highlight_kinds:  # only when computed, as the CLI does (M14-T07)
        snippet["kinds"] = [str(kind) for kind in hit.highlight_kinds]
    details["snippet"] = snippet
    return details


def browsed_details(file: BrowsedFile, roots: Sequence[Path]) -> dict[str, object]:
    """One file of a browse: no page and no text at any access level."""
    index, folder = relative_folder(file.path, roots)
    return {
        "document_id": file.file_id,
        "file_name": file_name_of(file.path),
        "indexed_folder": index,
        "folder": folder,
        "kind": str(file.kind),
        "modified": local_date(file.mtime_ns).isoformat(),
        "page_count": file.page_count,
        "not_fully_read": file.state is FileState.OCR_PENDING,
    }


def truncate(text: str, limit: int) -> tuple[str, bool]:
    """``text`` cut to at most ``limit`` characters, and whether anything was cut."""
    if len(text) <= limit:
        return text, False
    return text[:limit], True


def rounded_confidence(value: float | None) -> float | None:
    """An OCR confidence rounded to four places, or ``None`` for a text-layer page."""
    return None if value is None else round(value, 4)


def _highlight_pairs(hit: SearchHit) -> list[list[int]]:
    return [[start, end] for start, end in hit.highlights]
