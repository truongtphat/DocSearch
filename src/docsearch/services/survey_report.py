"""Rendering of a ``SurveyReport``: JSON-ready dict, Markdown text and summary rows.

No Typer or Rich here. With ``include_paths=False`` every path is removed, so the output holds
aggregate numbers only and may be copied into the public repository. Derived values (shares,
hours) are computed here once and reused by all renderers.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from docsearch.services.survey import SurveyReport
from docsearch.services.survey_tally import FileFact

SECONDS_PER_HOUR = 3600.0
SHARE_DIGITS = 4
HOURS_DIGITS = 1
_PDF_KIND = "pdf"
_NO_VALUE = "-"


def scanned_page_share(report: SurveyReport) -> float:
    """Scanned plus mixed pages over all PDF pages; 0.0 when there are no pages."""
    if report.pdf_pages == 0:
        return 0.0
    return round((report.pages_scanned + report.pages_mixed) / report.pdf_pages, SHARE_DIGITS)


def legacy_font_share(report: SurveyReport) -> float:
    """Legacy-font PDFs over all PDF files seen; 0.0 when there are no PDFs."""
    pdf_files = report.files_by_kind.get(_PDF_KIND, 0)
    if pdf_files == 0:
        return 0.0
    return round(report.legacy_font_files / pdf_files, SHARE_DIGITS)


def ocr_hours(report: SurveyReport) -> float:
    """Estimated OCR time in hours, one decimal place."""
    return round(report.ocr_seconds_estimate / SECONDS_PER_HOUR, HOURS_DIGITS)


def _posix(path: Path) -> str:
    return path.as_posix()


def _fact_dict(fact: FileFact, include_paths: bool) -> dict[str, object]:
    data: dict[str, object] = {"size": fact.size, "pages": fact.pages}
    if include_paths:
        data = {"path": _posix(fact.path), **data}
    return data


def report_to_dict(report: SurveyReport, *, include_paths: bool) -> dict[str, object]:
    """Every report field as JSON-ready values; paths use ``/`` separators.

    With ``include_paths=False`` the keys ``roots``, ``offline_roots``, ``deepest_path`` and
    every ``path`` inside the file lists are left out. ``offline_root_count`` stays.
    """
    data: dict[str, object] = {
        "files_seen": report.files_seen,
        "files_ok": report.files_ok,
        "files_failed": report.files_failed,
        "files_by_kind": dict(report.files_by_kind),
        "total_bytes": report.total_bytes,
        "pdf_pages": report.pdf_pages,
        "pages_text": report.pages_text,
        "pages_scanned": report.pages_scanned,
        "pages_mixed": report.pages_mixed,
        "files_with_scanned_pages": report.files_with_scanned_pages,
        "legacy_font_files": report.legacy_font_files,
        "failures": dict(report.failures),
        "reclassified_files": report.reclassified_files,
        "largest_files": [_fact_dict(fact, include_paths) for fact in report.largest_files],
        "most_pages_files": [_fact_dict(fact, include_paths) for fact in report.most_pages_files],
        "deepest_depth": report.deepest_depth,
        "longest_path_len": report.longest_path_len,
        "offline_root_count": len(report.offline_roots),
        "walk_errors": report.walk_errors,
        "ocr_seconds_estimate": report.ocr_seconds_estimate,
        "ocr_hours_estimate": ocr_hours(report),
        "scanned_page_share": scanned_page_share(report),
        "legacy_font_share": legacy_font_share(report),
        "elapsed_seconds": report.elapsed_seconds,
    }
    if include_paths:
        data["roots"] = [_posix(root) for root in report.roots]
        data["offline_roots"] = [_posix(root) for root in report.offline_roots]
        data["deepest_path"] = None if report.deepest_path is None else _posix(report.deepest_path)
    return data


def _count(value: int) -> str:
    return f"{value:,}"


def _percent(share: float) -> str:
    return f"{share:.1%}"


def summary_rows(report: SurveyReport) -> list[tuple[str, str]]:
    """The key numbers for the terminal summary table, already formatted."""
    return [
        ("Files seen", _count(report.files_seen)),
        ("Files readable", _count(report.files_ok)),
        ("Files with problems", _count(report.files_failed)),
        ("Total size (bytes)", _count(report.total_bytes)),
        ("PDF pages", _count(report.pdf_pages)),
        ("Text pages", _count(report.pages_text)),
        ("Scanned pages", _count(report.pages_scanned)),
        ("Mixed pages", _count(report.pages_mixed)),
        ("Scanned share", _percent(scanned_page_share(report))),
        ("Legacy font files", _count(report.legacy_font_files)),
        ("OCR estimate (hours)", f"{ocr_hours(report):.1f}"),
    ]


def problem_line(report: SurveyReport) -> str:
    """One line naming the failure reasons and counts, or a note that there are none."""
    if report.files_failed == 0:
        return "No problems found."
    reasons = ", ".join(
        f"{reason} {_count(count)}" for reason, count in sorted(report.failures.items())
    )
    return f"Problems: {_count(report.files_failed)} files ({reasons})"


def _md_cell(value: object) -> str:
    if value is None:
        return _NO_VALUE
    if isinstance(value, int):
        return _count(value)
    return str(value).replace("|", "\\|")


def _md_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    head = "| " + " | ".join(headers) + " |"
    rule = "|" + "|".join("---" for _ in headers) + "|"
    body = ["| " + " | ".join(_md_cell(cell) for cell in row) + " |" for row in rows]
    return [head, rule, *body, ""]


def _files_section(report: SurveyReport, include_paths: bool) -> list[str]:
    kinds = ", ".join(f"{kind}: {_count(n)}" for kind, n in sorted(report.files_by_kind.items()))
    rows: list[Sequence[object]] = [
        ("Files seen", report.files_seen),
        ("Files readable", report.files_ok),
        ("Files with problems", report.files_failed),
        ("Walk errors", report.walk_errors),
        ("Reclassified by content", report.reclassified_files),
        ("Total size (bytes)", report.total_bytes),
        ("By kind", kinds or _NO_VALUE),
        ("Offline roots", len(report.offline_roots)),
    ]
    if include_paths:
        rows.append(("Roots", ", ".join(_posix(root) for root in report.roots) or _NO_VALUE))
    return ["## Files", "", *_md_table(["Measure", "Value"], rows)]


def _pages_section(report: SurveyReport) -> list[str]:
    rows: list[Sequence[object]] = [
        ("PDF pages", report.pdf_pages),
        ("Text pages", report.pages_text),
        ("Scanned pages", report.pages_scanned),
        ("Mixed pages", report.pages_mixed),
        ("Scanned share", _percent(scanned_page_share(report))),
        ("Files with scanned pages", report.files_with_scanned_pages),
        ("Legacy font files", report.legacy_font_files),
        ("Legacy font share", _percent(legacy_font_share(report))),
    ]
    return ["## Pages", "", *_md_table(["Measure", "Value"], rows)]


def _problems_section(report: SurveyReport) -> list[str]:
    rows: list[Sequence[object]] = [
        (reason, count)
        for reason, count in sorted(report.failures.items(), key=lambda item: (-item[1], item[0]))
    ]
    if not rows:
        return ["## Problems", "", "No problems found.", ""]
    return ["## Problems", "", *_md_table(["Reason code", "Files"], rows)]


def _ocr_section(report: SurveyReport) -> list[str]:
    rows: list[Sequence[object]] = [
        ("Scanned and mixed pages", report.pages_scanned + report.pages_mixed),
        ("Estimated OCR seconds", f"{report.ocr_seconds_estimate:,.0f}"),
        ("Estimated OCR hours", f"{ocr_hours(report):.1f}"),
    ]
    return ["## OCR estimate", "", *_md_table(["Measure", "Value"], rows)]


def _ranked_section(title: str, facts: Sequence[FileFact], include_paths: bool) -> list[str]:
    headers = ["#", "Size (bytes)", "Pages"]
    if include_paths:
        headers.insert(1, "Path")
    rows: list[Sequence[object]] = []
    for rank, fact in enumerate(facts, start=1):
        cells: list[object] = [rank]
        if include_paths:
            cells.append(_posix(fact.path))
        cells.extend([fact.size, fact.pages])
        rows.append(cells)
    body = _md_table(headers, rows) if rows else ["No files.", ""]
    return [title, "", *body]


def render_markdown(report: SurveyReport, *, include_paths: bool, generated: date) -> str:
    """The report as Markdown. ``generated`` is passed in so the output is testable."""
    lines: list[str] = [
        "# DocSearch survey report",
        "",
        f"Generated: {generated.isoformat()}",
        "",
        *_files_section(report, include_paths),
        *_pages_section(report),
        *_problems_section(report),
        *_ocr_section(report),
        *_ranked_section("## Largest files", report.largest_files, include_paths),
        *_ranked_section("## Most pages", report.most_pages_files, include_paths),
    ]
    return "\n".join(lines).rstrip() + "\n"
