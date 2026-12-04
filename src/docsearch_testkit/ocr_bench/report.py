"""Markdown and JSON reports of the OCR grid. Contain only configurations and aggregates.

No document text, file name or path is written here; the callers pass summaries only.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from docsearch_testkit.ocr_bench.grid import OcrConfig, Summary

PERCENT_DECIMALS = 2
MB_DECIMALS = 1
SECONDS_DECIMALS = 2
TABLE_HEADER = "| Configuration | Pages | CER | CER no accent | s/page | Peak MB |"
TABLE_RULE = "| --- | ---: | ---: | ---: | ---: | ---: |"


def markdown_report(
    title: str, summaries: Sequence[Summary], recommended: Mapping[str, Summary]
) -> str:
    """One Markdown table per profile, each followed by its recommended configuration."""
    lines = [f"## {title}", ""]
    for profile in _profiles(summaries):
        rows = [summary for summary in summaries if summary.profile == profile]
        lines.extend([f"### {profile}", "", TABLE_HEADER, TABLE_RULE])
        lines.extend(_table_row(summary) for summary in rows)
        best = recommended.get(profile)
        if best is not None:
            lines.extend(["", f"Recommended: {_recommendation_text(best)}"])
        lines.append("")
    return "\n".join(lines)


def json_report(
    title: str, summaries: Sequence[Summary], recommended: Mapping[str, Summary]
) -> dict[str, object]:
    """The same content as :func:`markdown_report` as plain data."""
    profiles: dict[str, object] = {}
    for profile in _profiles(summaries):
        rows = [_json_row(s) for s in summaries if s.profile == profile]
        best = recommended.get(profile)
        profiles[profile] = {
            "rows": rows,
            "recommended": None if best is None else best.config.label,
        }
    return {"title": title, "profiles": profiles}


def _profiles(summaries: Sequence[Summary]) -> list[str]:
    seen: dict[str, None] = {}
    for summary in summaries:
        seen.setdefault(summary.profile, None)
    return list(seen)


def _table_row(summary: Summary) -> str:
    return (
        f"| {summary.config.label} | {summary.pages} "
        f"| {_percent(summary.cer)} | {_percent(summary.cer_no_accent)} "
        f"| {summary.sec_per_page:.{SECONDS_DECIMALS}f} | {summary.peak_mb:.{MB_DECIMALS}f} |"
    )


def _recommendation_text(summary: Summary) -> str:
    return (
        f"{summary.config.label} (CER {_percent(summary.cer)}, "
        f"{summary.sec_per_page:.{SECONDS_DECIMALS}f} s/page)"
    )


def _percent(fraction: float) -> str:
    return f"{fraction * 100:.{PERCENT_DECIMALS}f} %"


def _json_row(summary: Summary) -> dict[str, object]:
    config: OcrConfig = summary.config
    return {
        "engine": config.engine,
        "dpi": config.dpi,
        "model": config.model,
        "preprocess": config.preprocess,
        "pages": summary.pages,
        "cer": round(summary.cer, 6),
        "cer_no_accent": round(summary.cer_no_accent, 6),
        "sec_per_page": round(summary.sec_per_page, 4),
        "peak_mb": round(summary.peak_mb, 2),
    }
