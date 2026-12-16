"""Survey: one streaming pass over the source folders that describes the document set.

``SurveyService.run`` walks each root once, sniffs every candidate file and, for PDFs,
counts pages by kind (text, scanned, mixed) through the classifier callable. Page text
is discarded page by page. A file's counts are merged into the report only after the
file finished without an error, so a failing file adds no pages. The counting helpers
live in ``survey_tally.py``.

Counting rules:

- A ``WalkEntry`` that is a PDF, DOCX, DOC, e-invoice XML or other XML, or that fails, is
  "seen". Each seen entry ends as exactly one of ``files_ok`` or ``files_failed``. Only
  PDFs have their pages counted. Other kinds (e.g. XLSX) are not counted anywhere.
- A ``WalkError`` (unreadable file or folder) counts under its reason and in
  ``files_failed``, but not in ``files_seen``, because no file entry exists for it. It is
  also counted in ``walk_errors``, so ``files_seen + walk_errors == files_ok + files_failed``.
- ``files_by_kind`` uses the sniffed kind for good files and the kind the extension
  claims for failed files.
- Memory: per-file data is dropped after each file. Only counters and two bounded heaps
  of ``TOP_N`` entries are kept for the whole run.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import RootOfflineError
from docsearch.common.timing import Stopwatch
from docsearch.config.settings import ClassifySettings, Settings
from docsearch.domain.enums import FileKind
from docsearch.extractors.pdf_classify import ClassifiedPage, classify_pdf
from docsearch.scanning.sniff import SniffResult, kind_from_extension, sniff
from docsearch.scanning.walker import Walker, WalkError, WalkEvent
from docsearch.services.failures import failure_reason_for
from docsearch.services.survey_tally import TOP_N, FileFact, Outcome, PdfScan, Tally

__all__ = [
    "DEFAULT_SEC_PER_PAGE",
    "PROGRESS_EVERY",
    "TOP_N",
    "FileFact",
    "SurveyProgress",
    "SurveyReport",
    "SurveyService",
]

DEFAULT_SEC_PER_PAGE = 3.0  # measured by M3-T05 (D-046): Tesseract fast, 300 DPI, 1.6-3.7 s/page
PROGRESS_EVERY = 100
_COUNTED_KINDS = frozenset(
    {FileKind.PDF, FileKind.DOCX, FileKind.DOC, FileKind.EINVOICE, FileKind.OTHER_XML}
)


@dataclass(frozen=True, slots=True)
class SurveyReport:
    """Numbers describing the document set. Holds paths, never document text."""

    roots: tuple[Path, ...]
    files_seen: int
    files_ok: int
    files_failed: int
    files_by_kind: Mapping[str, int]
    total_bytes: int
    pdf_pages: int
    pages_text: int
    pages_scanned: int
    pages_mixed: int
    files_with_scanned_pages: int
    legacy_font_files: int
    failures: Mapping[str, int]
    reclassified_files: int
    largest_files: tuple[FileFact, ...]
    most_pages_files: tuple[FileFact, ...]
    deepest_path: Path | None
    deepest_depth: int
    longest_path_len: int
    offline_roots: tuple[Path, ...]
    walk_errors: int
    ocr_seconds_estimate: float
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class SurveyProgress:
    """Sent to the progress callback every ``PROGRESS_EVERY`` files and once at the end."""

    files_seen: int
    current_root: Path


def _build_report(
    tally: Tally,
    roots: tuple[Path, ...],
    workers: int,
    sec_per_page: float,
    elapsed: float,
) -> SurveyReport:
    scanned_pages = tally.pages_scanned + tally.pages_mixed
    return SurveyReport(
        roots=roots,
        files_seen=tally.files_seen,
        files_ok=tally.files_ok,
        files_failed=tally.files_failed,
        files_by_kind=dict(tally.files_by_kind),
        total_bytes=tally.total_bytes,
        pdf_pages=tally.pdf_pages,
        pages_text=tally.pages_text,
        pages_scanned=tally.pages_scanned,
        pages_mixed=tally.pages_mixed,
        files_with_scanned_pages=tally.files_with_scanned_pages,
        legacy_font_files=tally.legacy_font_files,
        failures=dict(tally.failures),
        reclassified_files=tally.reclassified_files,
        largest_files=tally.largest.ranked(),
        most_pages_files=tally.most_pages.ranked(),
        deepest_path=tally.deepest_path,
        deepest_depth=tally.deepest_depth,
        longest_path_len=tally.longest_path_len,
        offline_roots=tuple(tally.offline_roots),
        walk_errors=tally.walk_errors,
        ocr_seconds_estimate=sec_per_page * scanned_pages / workers,
        elapsed_seconds=elapsed,
    )


class SurveyService:
    """Describes the document set under the source roots. Every collaborator is injected."""

    def __init__(
        self,
        settings: Settings,
        walker: Walker,
        sniffer: Callable[[Path], SniffResult] = sniff,
        classifier: Callable[[Path, ClassifySettings], Iterable[ClassifiedPage]] = classify_pdf,
        sec_per_page: float = DEFAULT_SEC_PER_PAGE,
    ) -> None:
        self._settings = settings
        self._walker = walker
        self._sniffer = sniffer
        self._classifier = classifier
        self._sec_per_page = sec_per_page

    def run(
        self,
        roots: Sequence[Path] | None = None,
        progress: Callable[[SurveyProgress], None] | None = None,
    ) -> SurveyReport:
        """Survey ``roots`` (default: the configured roots) and return the report.

        An offline root is listed in ``offline_roots`` and the other roots still run.
        """
        chosen = tuple(self._settings.roots if roots is None else roots)
        tally = Tally()
        clock = Stopwatch()
        with clock:
            for root in chosen:
                self._survey_root(root, tally, progress)
            if progress is not None:
                progress(SurveyProgress(tally.files_seen, chosen[-1] if chosen else Path()))
        workers = max(1, self._settings.workers)
        return _build_report(tally, chosen, workers, self._sec_per_page, clock.elapsed)

    def _survey_root(
        self,
        root: Path,
        tally: Tally,
        progress: Callable[[SurveyProgress], None] | None,
    ) -> None:
        try:
            for event in self._walker.walk([root]):
                self._handle_event(event, root, tally, progress)
        except RootOfflineError:
            tally.offline_roots.append(root)

    def _handle_event(
        self,
        event: WalkEvent,
        root: Path,
        tally: Tally,
        progress: Callable[[SurveyProgress], None] | None,
    ) -> None:
        if isinstance(event, WalkError):
            tally.walk_error(event.reason)
            return
        outcome = self._outcome(event.path)
        if outcome is None:
            return
        tally.see(event, root, outcome.kind)
        if progress is not None and tally.files_seen % PROGRESS_EVERY == 0:
            progress(SurveyProgress(tally.files_seen, root))
        if outcome.failure is None:
            tally.succeed(event, outcome)
        else:
            tally.fail(outcome.failure)

    def _outcome(self, path: Path) -> Outcome | None:
        """Sniff and, for PDFs, count pages. Returns None for kinds that are not counted."""
        ext_kind = kind_from_extension(path.name)
        try:
            result = self._sniffer(path)
            if result.failure is not None:
                return Outcome(ext_kind, result.failure)
            if result.kind not in _COUNTED_KINDS:
                return None
            scan = self._scan_pdf(path) if result.kind is FileKind.PDF else None
        except Exception as exc:  # file boundary: the failure is recorded, never dropped
            return Outcome(ext_kind, failure_reason_for(exc))
        return Outcome(result.kind, reclassified=result.reclassified, scan=scan)

    def _scan_pdf(self, path: Path) -> PdfScan:
        scan = PdfScan()
        for page in self._classifier(path, self._settings.classify):
            scan.add(page)
        return scan
