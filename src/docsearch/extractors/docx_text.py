"""Streaming reader of WordprocessingML parts (``word/document.xml`` and its stories).

The body is read with ``iterparse``: each top-level body child is complete when its end event
arrives, is turned into lines, and is then cleared and removed from the body, so memory stays
flat. Paragraphs, tables, text boxes and sections follow the unit rules of M4-T01. Headers,
footers and notes are small and are read whole.

The functions here raise ``CorruptFileError`` (without a path); ``docx.py`` adds the path.
Nothing here opens a file: the caller passes an open ``zipfile.ZipFile``.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass

from docsearch.common.errors import CorruptFileError
from docsearch.extractors.docx_legacy import convert_run, has_legacy_run

MAX_UNIT_CHARS = 4000
MAX_PART_BYTES = 1 << 30  # a part larger than 1 GiB is treated as a zip bomb
DOCUMENT_MEMBER = "word/document.xml"
NOTE_MEMBERS = ("word/footnotes.xml", "word/endnotes.xml")
SKIPPED_NOTE_TYPES = frozenset({"separator", "continuationSeparator", "continuationNotice"})

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_BODY = _W + "body"
_PARAGRAPH = _W + "p"
_TABLE = _W + "tbl"
_ROW = _W + "tr"
_CELL = _W + "tc"
_TEXT = _W + "t"
_RUN = _W + "r"
_TAB = _W + "tab"
_BREAK = _W + "br"
_CARRIAGE_RETURN = _W + "cr"
_NO_BREAK_HYPHEN = _W + "noBreakHyphen"
_TEXT_BOX = _W + "txbxContent"
_SECTION_PR = _W + "sectPr"
_PARAGRAPH_PR = _W + "pPr"
_DELETED_TEXT = _W + "delText"
_INSTRUCTION = _W + "instrText"
_ALTERNATE = _MC + "AlternateContent"
_CHOICE = _MC + "Choice"
_FALLBACK = _MC + "Fallback"
_SKIPPED_IN_RUNS = frozenset({_PARAGRAPH_PR, _DELETED_TEXT, _INSTRUCTION})
# Body depth in iterparse events: document root = 1, body = 2, body children = 3.
_BODY_DEPTH = 2
_BODY_CHILD_DEPTH = 3


def effective_children(elem: ET.Element) -> Iterator[ET.Element]:
    """Children of ``elem`` that carry content: ``mc:Choice`` is read, ``mc:Fallback`` is not."""
    for child in elem:
        if child.tag == _ALTERNATE:
            for choice in child:
                if choice.tag == _CHOICE:
                    yield from choice
        elif child.tag != _FALLBACK:
            yield child


def _collect_runs(elem: ET.Element, parts: list[str], boxes: list[ET.Element]) -> None:
    """Append the text of the runs under ``elem`` to ``parts``; text boxes go to ``boxes``."""
    for child in effective_children(elem):
        tag = child.tag
        if tag == _TEXT:
            parts.append(child.text or "")
        elif tag == _TAB:
            parts.append("\t")
        elif tag in (_BREAK, _CARRIAGE_RETURN):
            parts.append("\n")
        elif tag == _NO_BREAK_HYPHEN:
            parts.append("-")
        elif tag == _TEXT_BOX:
            boxes.append(child)
        elif tag == _RUN:
            _collect_run(child, parts, boxes)
        elif tag not in _SKIPPED_IN_RUNS:
            _collect_runs(child, parts, boxes)


def _collect_run(run: ET.Element, parts: list[str], boxes: list[ET.Element]) -> None:
    """Append one run's text, decoded when the run's font is a legacy Vietnamese font."""
    run_parts: list[str] = []
    _collect_runs(run, run_parts, boxes)
    parts.append(convert_run(run, "".join(run_parts)))


def paragraph_lines(para: ET.Element) -> list[str]:
    """Lines of one paragraph: its own line (unless empty), then the lines of its text boxes."""
    parts: list[str] = []
    boxes: list[ET.Element] = []
    _collect_runs(para, parts, boxes)
    line = "".join(parts)
    lines = [line] if line.strip(" ") else []
    for box in boxes:
        lines.extend(container_lines(box))
    return lines


def table_lines(table: ET.Element) -> list[str]:
    """One line per row (cells joined by tabs), nested tables' rows after their row line."""
    lines: list[str] = []
    for row in effective_children(table):
        if row.tag != _ROW:
            continue
        cell_texts: list[str] = []
        nested: list[str] = []
        for cell in effective_children(row):
            if cell.tag == _CELL:
                cell_texts.append(_cell_text(cell))
                nested.extend(_nested_table_lines(cell))
        if any(text.strip(" ") for text in cell_texts):
            lines.append("\t".join(cell_texts))
        lines.extend(nested)
    return lines


def _cell_text(cell: ET.Element) -> str:
    paragraphs = [para for para in effective_children(cell) if para.tag == _PARAGRAPH]
    return " ".join(line for para in paragraphs for line in paragraph_lines(para))


def _nested_table_lines(cell: ET.Element) -> list[str]:
    lines: list[str] = []
    for child in effective_children(cell):
        if child.tag == _TABLE:
            lines.extend(table_lines(child))
    return lines


def container_lines(elem: ET.Element) -> list[str]:
    """Lines of a block container (text box, note, header, body child of unknown type)."""
    lines: list[str] = []
    for child in effective_children(elem):
        lines.extend(block_lines(child))
    return lines


def block_lines(elem: ET.Element) -> list[str]:
    """Lines of one block element: a paragraph, a table, or a container of blocks."""
    if elem.tag == _PARAGRAPH:
        return paragraph_lines(elem)
    if elem.tag == _TABLE:
        return table_lines(elem)
    return container_lines(elem)


def closes_section(elem: ET.Element) -> bool:
    """True for a body-level ``sectPr`` or a paragraph whose ``pPr`` holds a ``sectPr``."""
    if elem.tag == _SECTION_PR:
        return True
    return elem.tag == _PARAGRAPH and elem.find(_PARAGRAPH_PR + "/" + _SECTION_PR) is not None


@dataclass
class Section:
    """The lines of one body section; ``legacy`` is True when some run was decoded."""

    lines: list[str]
    legacy: bool = False


def iter_sections(zf: zipfile.ZipFile) -> Iterator[Section]:
    """Yield each non-empty body section, in document order, one at a time."""
    with zf.open(_checked_info(zf, DOCUMENT_MEMBER)) as stream:
        current: list[str] = []
        legacy = False
        body: ET.Element | None = None
        depth = 0
        for event, elem in ET.iterparse(stream, events=("start", "end")):
            if event == "start":
                depth += 1
                if depth == _BODY_DEPTH and elem.tag == _BODY:
                    body = elem
                continue
            if depth == _BODY_CHILD_DEPTH and body is not None:
                legacy = has_legacy_run(elem) or legacy
                current.extend(block_lines(elem))
                if closes_section(elem):
                    if current:
                        yield Section(current, legacy)
                    current, legacy = [], False
                elem.clear()
                body.remove(elem)
            elif depth == _BODY_DEPTH and elem.tag == _BODY and current:
                yield Section(current, legacy)
                current, legacy = [], False
            depth -= 1


def story_lines(zf: zipfile.ZipFile, member: str) -> list[str]:
    """Lines of a header or footer part (a whole, small XML part)."""
    root = _parse_part(zf, member)
    return container_lines(root)


def note_lines(zf: zipfile.ZipFile, member: str) -> list[str]:
    """Lines of the real notes of a footnote or endnote part; separators and ids below 1 skipped."""
    root = _parse_part(zf, member)
    lines: list[str] = []
    for note in root:
        if note.get(_W + "type") in SKIPPED_NOTE_TYPES or _note_id(note) < 1:
            continue
        lines.extend(container_lines(note))
    return lines


def _note_id(note: ET.Element) -> int:
    try:
        return int(note.get(_W + "id", "-1"))
    except ValueError:
        return -1


def _parse_part(zf: zipfile.ZipFile, member: str) -> ET.Element:
    with zf.open(_checked_info(zf, member)) as stream:
        return ET.parse(stream).getroot()


def _checked_info(zf: zipfile.ZipFile, member: str) -> zipfile.ZipInfo:
    """Return the ZipInfo of ``member``; a missing member or a zip bomb is corrupt."""
    try:
        info = zf.getinfo(member)
    except KeyError as exc:
        raise CorruptFileError("DOCX has no document part") from exc
    if info.file_size > MAX_PART_BYTES:
        raise CorruptFileError("DOCX part is too large")
    return info


def split_long(text: str, limit: int = MAX_UNIT_CHARS) -> Iterator[str]:
    """Yield ``text`` in consecutive parts of at most ``limit`` characters.

    Parts are cut at line boundaries (``"\\n"``) where possible. A line longer than ``limit``
    is cut after its last space before ``limit`` (or hard-cut at ``limit``), so joining the
    parts with ``"\\n"`` gives back the text when every cut was at a line boundary.
    """
    if len(text) <= limit:
        yield text
        return
    part = ""
    started = False
    for line in text.split("\n"):
        for piece, new_line in _line_pieces(line, limit):
            separator = "\n" if new_line and started else ""
            if started and len(part) + len(separator) + len(piece) > limit:
                yield part
                part = piece
            else:
                part = part + separator + piece
            started = True
    if started:
        yield part


def _line_pieces(line: str, limit: int) -> Iterator[tuple[str, bool]]:
    """Cut one line into pieces of at most ``limit``; the first piece starts the line."""
    rest = line
    first = True
    while len(rest) > limit:
        cut = _cut_point(rest, limit)
        yield rest[:cut], first
        rest = rest[cut:]
        first = False
    yield rest, first


def _cut_point(text: str, limit: int) -> int:
    space = text.rfind(" ", 0, limit)
    return space + 1 if space >= 0 else limit
