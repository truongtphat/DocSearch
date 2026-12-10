"""Golden query files: the format, a validating loader and a TOML writer (M0-T08).

A golden list is a TOML file of searches. Each query says where it must be found
(``expect``) and where it must not be (``must_not``). The format is documented with a full
example in ``tests/fixtures/golden/schema.md``. The loader reads with ``tomllib``; the
writer produces TOML by hand so no TOML writer dependency is needed.

Errors name the file, the query number, its id and the field, and never echo document text.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import MatchType

ALLOWED_TAGS = frozenset(
    {
        "accents",
        "no_accents",
        "d_letter",
        "case",
        "phrase",
        "word",
        "number",
        "date",
        "money",
        "code",
        "person_name",
        "company_name",
        "english",
        "line_break",
        "table",
        "header_footer",
        "negative",
        "ocr",
    }
)
ALLOWED_QUERY_KEYS = frozenset({"id", "query", "tags", "author", "options", "expect", "must_not"})
ALLOWED_OPTION_KEYS = frozenset({"exact", "fuzzy", "type", "folder", "match"})
ALLOWED_LOCATION_KEYS = frozenset({"file", "page"})
ID_PATTERN = re.compile(r"[a-z0-9-]+")
TAG_NEGATIVE = "negative"


class GoldenFormatError(DocSearchError):
    """A golden query file is malformed. The message names the file, query, id and field."""


@dataclass(frozen=True)
class Location:
    """A file, optionally one page of it (``page=None`` means the whole file)."""

    file: str
    page: int | None = None


@dataclass(frozen=True)
class QueryOptions:
    """Optional search settings. ``kind`` is written as ``type`` in the TOML file.

    ``match`` is the match type (M11-T09); it is written only when it is not ``all``.
    """

    exact: bool = False
    fuzzy: bool = False
    kind: FileKind | None = None
    folder: str | None = None
    match: MatchType = MatchType.ALL


@dataclass(frozen=True)
class GoldenQuery:
    """One golden search with the locations it must and must not return."""

    id: str
    query: str
    expect: tuple[Location, ...]
    must_not: tuple[Location, ...]
    options: QueryOptions
    tags: frozenset[str]
    author: str


@dataclass(frozen=True)
class _Context:
    """Where a validation problem happened: file, 1-based query number and id."""

    path: Path
    index: int
    qid: str

    def error(self, field: str, problem: str) -> GoldenFormatError:
        return GoldenFormatError(
            f"{self.path}: query #{self.index} (id={self.qid}): {field}: {problem}"
        )


def load_golden(path: Path) -> list[GoldenQuery]:
    """Read and validate a golden file; raise ``GoldenFormatError`` on the first problem."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise GoldenFormatError(f"{path}: invalid TOML: {exc}") from exc
    _check_top_level(path, data)
    queries: list[GoldenQuery] = []
    seen: dict[str, int] = {}
    for index, raw in enumerate(data.get("query", []), start=1):
        qid = str(raw.get("id", "<missing>")) if isinstance(raw, Mapping) else "<missing>"
        ctx = _Context(path, index, qid)
        if not isinstance(raw, Mapping):
            raise ctx.error("query", "must be a table")
        query = _parse_query(ctx, raw)
        if query.id in seen:
            raise ctx.error("id", f"duplicate of query #{seen[query.id]}")
        seen[query.id] = index
        queries.append(query)
    return queries


def _check_top_level(path: Path, data: Mapping[str, Any]) -> None:
    unknown = sorted(set(data) - {"query"})
    if unknown:
        raise GoldenFormatError(f"{path}: top-level: unknown key {unknown[0]!r}")
    if not isinstance(data.get("query", []), list):
        raise GoldenFormatError(f"{path}: query: must be an array of tables ([[query]])")


def _parse_query(ctx: _Context, raw: Mapping[str, Any]) -> GoldenQuery:
    unknown = sorted(set(raw) - ALLOWED_QUERY_KEYS)
    if unknown:
        raise ctx.error(unknown[0], "unknown key")
    qid = _parse_id(ctx, raw)
    text = raw.get("query")
    if not isinstance(text, str) or not text.strip():
        raise ctx.error("query", "missing or empty")
    tags = _parse_tags(ctx, raw.get("tags", []))
    author = raw.get("author")
    if not isinstance(author, str) or not author.strip():
        raise ctx.error("author", "missing or empty")
    expect = _parse_locations(ctx, raw.get("expect", []), "expect")
    if not expect and TAG_NEGATIVE not in tags:
        raise ctx.error("expect", "empty; only a query with tag 'negative' may expect nothing")
    return GoldenQuery(
        id=qid,
        query=text,
        expect=expect,
        must_not=_parse_locations(ctx, raw.get("must_not", []), "must_not"),
        options=_parse_options(ctx, raw.get("options", {})),
        tags=tags,
        author=author,
    )


def _parse_id(ctx: _Context, raw: Mapping[str, Any]) -> str:
    value = raw.get("id")
    if value is None:
        raise ctx.error("id", "missing")
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise ctx.error("id", "must match [a-z0-9-]+")
    return value


def _parse_tags(ctx: _Context, value: Any) -> frozenset[str]:
    if not isinstance(value, list):
        raise ctx.error("tags", "must be a list of strings")
    for tag in value:
        if not isinstance(tag, str) or tag not in ALLOWED_TAGS:
            raise ctx.error("tags", f"unknown tag {tag!r}")
    return frozenset(value)


def _parse_options(ctx: _Context, value: Any) -> QueryOptions:
    if not isinstance(value, Mapping):
        raise ctx.error("options", "must be a table")
    for key in value:
        if key not in ALLOWED_OPTION_KEYS:
            raise ctx.error("options", f"unknown option {key!r}")
    exact = _bool_option(ctx, value, "exact")
    fuzzy = _bool_option(ctx, value, "fuzzy")
    kind = _kind_option(ctx, value)
    folder = value.get("folder")
    if folder is not None and not isinstance(folder, str):
        raise ctx.error("options.folder", "must be a string")
    return QueryOptions(
        exact=exact, fuzzy=fuzzy, kind=kind, folder=folder, match=_match_option(ctx, value)
    )


def _match_option(ctx: _Context, value: Mapping[str, Any]) -> MatchType:
    if "match" not in value:
        return MatchType.ALL
    try:
        return MatchType(value["match"])
    except ValueError as exc:
        raise ctx.error("options.match", "not a known match type") from exc


def _bool_option(ctx: _Context, value: Mapping[str, Any], key: str) -> bool:
    flag = value.get(key, False)
    if not isinstance(flag, bool):
        raise ctx.error(f"options.{key}", "must be true or false")
    return flag


def _kind_option(ctx: _Context, value: Mapping[str, Any]) -> FileKind | None:
    if "type" not in value:
        return None
    try:
        return FileKind(value["type"])
    except ValueError as exc:
        raise ctx.error("options.type", "not a known file type") from exc


def _parse_locations(ctx: _Context, value: Any, field: str) -> tuple[Location, ...]:
    if not isinstance(value, list):
        raise ctx.error(field, "must be a list of tables")
    return tuple(_parse_location(ctx, item, field) for item in value)


def _parse_location(ctx: _Context, item: Any, field: str) -> Location:
    if not isinstance(item, Mapping):
        raise ctx.error(field, "each entry must be a table with a file")
    unknown = sorted(set(item) - ALLOWED_LOCATION_KEYS)
    if unknown:
        raise ctx.error(field, f"unknown key {unknown[0]!r}")
    file = item.get("file")
    if not isinstance(file, str) or not file:
        raise ctx.error(f"{field}.file", "missing or not a string")
    if "\\" in file:
        raise ctx.error(f"{field}.file", "use / separators, not backslashes")
    page = item.get("page")
    if page is not None and (isinstance(page, bool) or not isinstance(page, int) or page < 1):
        raise ctx.error(f"{field}.page", "must be an integer of 1 or more")
    return Location(file=file, page=page)


def dump_golden(queries: Iterable[GoldenQuery], path: Path) -> None:
    """Write queries as a golden TOML file that ``load_golden`` reads back unchanged."""
    text = "".join(_render_query(query) for query in queries)
    path.write_text(text, encoding="utf-8", newline="\n")


def _render_query(query: GoldenQuery) -> str:
    tags = ", ".join(_text(tag) for tag in sorted(query.tags))
    return "\n".join(
        [
            "[[query]]",
            f"id = {_text(query.id)}",
            f"query = {_text(query.query)}",
            f"tags = [{tags}]",
            f"author = {_text(query.author)}",
            f"options = {_render_options(query.options)}",
            f"expect = {_render_locations(query.expect)}",
            f"must_not = {_render_locations(query.must_not)}",
            "",
        ]
    )


def _render_options(options: QueryOptions) -> str:
    parts = [f"exact = {_bool(options.exact)}", f"fuzzy = {_bool(options.fuzzy)}"]
    if options.kind is not None:
        parts.append(f"type = {_text(options.kind.value)}")
    if options.folder is not None:
        parts.append(f"folder = {_text(options.folder)}")
    if options.match is not MatchType.ALL:
        parts.append(f"match = {_text(options.match.value)}")
    return "{ " + ", ".join(parts) + " }"


def _render_locations(locations: tuple[Location, ...]) -> str:
    if not locations:
        return "[]"
    items = []
    for location in locations:
        parts = [f"file = {_text(location.file)}"]
        if location.page is not None:
            parts.append(f"page = {location.page}")
        items.append("{ " + ", ".join(parts) + " }")
    return "[ " + ", ".join(items) + " ]"


def _text(value: str) -> str:
    """Render a TOML basic string. JSON escaping is valid TOML for every character we write."""
    return json.dumps(value, ensure_ascii=False)


def _bool(value: bool) -> str:
    return "true" if value else "false"
