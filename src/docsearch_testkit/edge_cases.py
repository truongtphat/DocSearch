# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Set C generator: edge-case files, each with the outcome indexing must reach (M3-T12).

``generate_set_c`` writes one folder per case under ``out_dir`` and returns an
:class:`EdgeCase` per file: its path, whether it must be indexed or recorded as failed, and
the failure reason in the second case. Every file is synthetic and fictional. The
robustness test iterates the returned cases, so a new builder only has to be added to
``BUILDERS``.

Scanned pages are pictures of a text line rendered here (no text layer), so real OCR can
read them. A locked file is only made on Windows (``needs_lock``: the test holds the lock).
"""

from __future__ import annotations

import functools
import io
import random
import sys
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import pymupdf
from PIL import Image

from docsearch.common.fs import to_os_path
from docsearch.domain.enums import FailureReason
from docsearch_testkit import corpus

Outcome = Literal["indexed", "failed"]
SET_C_SEED = 4321
BIG_PAGES = 1000
LONG_PATH_MIN = 260
SCAN_DPI = 300
SCANNED_LINE = "Biên bản nghiệm thu công việc số 01 ngày 15/03/2024."
USER_CODE = "demo-open-1"  # fictional open code of the encrypted case (not a secret)
OWNER_CODE = "demo-owner-2"
FONT_NAME = "notos"
PAGE_SIZE = pymupdf.paper_rect("a4")
METADATA = {
    "producer": "docsearch_testkit",
    "creationDate": "D:20240101000000",
    "modDate": "D:20240101000000",
}
_LONG_SEGMENT = "Thư mục dài có tên khá dài để thử đường dẫn"
_LONG_FILE_NAME = "Báo cáo dài.pdf"


@dataclass(frozen=True)
class EdgeCase:
    """One generated file and the outcome indexing must reach.

    ``reason`` is set exactly when ``expected`` is ``"failed"``. ``needs_lock`` asks the
    caller to hold a Windows byte-range lock on the file while indexing runs.
    """

    path: Path
    expected: Outcome
    reason: FailureReason | None = None
    needs_lock: bool = False
    pages: int | None = None  # page rows expected after indexing (indexed cases only)

    def __post_init__(self) -> None:
        if (self.expected == "failed") != (self.reason is not None):
            raise ValueError("a failed case needs a reason; an indexed case must have none")


@dataclass(frozen=True)
class _Params:
    rng: random.Random
    big_pages: int


Builder = Callable[[Path, _Params], list[EdgeCase]]


def generate_set_c(
    out_dir: Path, *, seed: int = SET_C_SEED, big_pages: int = BIG_PAGES
) -> list[EdgeCase]:
    """Write every edge case under ``out_dir`` and return them in builder order.

    ``big_pages`` is the page count of the tiny-pages case (1000 for the full set, 60 for the
    fast test). The same seed always gives the same texts.
    """
    if big_pages < 1:
        raise ValueError("big_pages must be at least 1")
    out_dir.mkdir(parents=True, exist_ok=True)
    params = _Params(rng=random.Random(seed), big_pages=big_pages)
    return [case for builder in BUILDERS for case in builder(out_dir, params)]


# ----- PDF and file helpers ----------------------------------------------------------------


@functools.cache
def _font() -> pymupdf.Font:
    """The bundled font with Vietnamese glyphs. Loaded once; never modified."""
    return pymupdf.Font(FONT_NAME)


def _new_doc() -> pymupdf.Document:
    return pymupdf.open()


def _text_page(doc: pymupdf.Document, text: str, rotation: int = 0) -> None:
    page = doc.new_page(width=PAGE_SIZE.width, height=PAGE_SIZE.height)
    page.insert_font(fontname=FONT_NAME, fontbuffer=_font().buffer)
    page.insert_text((56, 100), text, fontname=FONT_NAME, fontsize=11)
    if rotation:
        page.set_rotation(rotation)


def _render_page(text: str | None) -> bytes:
    """Greyscale PNG of one page with ``text`` (or a blank sheet when None)."""
    source = _new_doc()
    try:
        if text is None:
            source.new_page(width=PAGE_SIZE.width, height=PAGE_SIZE.height)
        else:
            _text_page(source, text)
        pix = source[0].get_pixmap(dpi=SCAN_DPI, colorspace=pymupdf.csGRAY)
        return bytes(pix.tobytes("png"))
    finally:
        source.close()


def _scan_page(doc: pymupdf.Document, text: str | None) -> None:
    """Add a page that holds only a picture: no text layer, as a scanner makes it."""
    page = doc.new_page(width=PAGE_SIZE.width, height=PAGE_SIZE.height)
    page.insert_image(page.rect, stream=_render_page(text))


def _finish(doc: pymupdf.Document, **save_options: Any) -> bytes:
    """Set fixed metadata, serialise the document (``save_options`` go to PyMuPDF) and close it."""
    try:
        doc.set_metadata(METADATA)
        return bytes(doc.tobytes(garbage=3, deflate=True, **save_options))
    finally:
        doc.close()


def _text_pdf(lines: Sequence[str]) -> bytes:
    doc = _new_doc()
    for line in lines:
        _text_page(doc, line)
    return _finish(doc)


def _write(path: Path, data: bytes) -> Path:
    """Write a generated file (never a user file). Long paths use the extended prefix."""
    Path(to_os_path(path.parent)).mkdir(parents=True, exist_ok=True)
    Path(to_os_path(path)).write_bytes(data)
    return path


def _page_text(params: _Params, label: str) -> str:
    return f"{label}: số tiền {corpus.amount(params.rng)}, ngày {corpus.date(params.rng)}"


# ----- builders: one function per edge case ------------------------------------------------


def _encrypted(out: Path, params: _Params) -> list[EdgeCase]:
    doc = _new_doc()
    _text_page(doc, _page_text(params, "Mã hóa"))
    data = _finish(
        doc, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=USER_CODE, owner_pw=OWNER_CODE
    )
    path = _write(out / "encrypted" / "Tài liệu mã hóa.pdf", data)
    return [EdgeCase(path, "failed", FailureReason.ENCRYPTED)]


def _corrupt(out: Path, params: _Params) -> list[EdgeCase]:
    data = _text_pdf([_page_text(params, "Cắt cụt"), _page_text(params, "Trang hai")])
    path = _write(out / "corrupt" / "Tệp bị cắt cụt.pdf", data[: len(data) // 2])
    return [EdgeCase(path, "failed", FailureReason.CORRUPT)]


def _zero_byte(out: Path, params: _Params) -> list[EdgeCase]:
    path = _write(out / "zero_byte" / "Tệp rỗng.pdf", b"")
    return [EdgeCase(path, "failed", FailureReason.EMPTY_FILE)]


def _big_pages(out: Path, params: _Params) -> list[EdgeCase]:
    doc = _new_doc()
    for number in range(1, params.big_pages + 1):
        _text_page(doc, f"Trang {number}/{params.big_pages}")
    path = _write(out / "big_pages" / "Nhiều trang nhỏ.pdf", _finish(doc))
    return [EdgeCase(path, "indexed", pages=params.big_pages)]


def _rotated(out: Path, params: _Params) -> list[EdgeCase]:
    doc = _new_doc()
    for rotation in (90, 180, 270):
        _text_page(doc, _page_text(params, f"Xoay {rotation}"), rotation=rotation)
    path = _write(out / "rotated" / "Trang xoay.pdf", _finish(doc))
    return [EdgeCase(path, "indexed", pages=3)]


def _mixed(out: Path, params: _Params) -> list[EdgeCase]:
    doc = _new_doc()
    _text_page(doc, _page_text(params, "Trang chữ"))
    _scan_page(doc, SCANNED_LINE)
    _text_page(doc, _page_text(params, "Trang chữ sau"))
    path = _write(out / "mixed" / "Chữ và scan.pdf", _finish(doc))
    return [EdgeCase(path, "indexed", pages=3)]


def _blank_scan(out: Path, params: _Params) -> list[EdgeCase]:
    doc = _new_doc()
    _scan_page(doc, None)
    path = _write(out / "blank_scan" / "Scan trang trắng.pdf", _finish(doc))
    return [EdgeCase(path, "indexed", pages=1)]


def _in_form(text: str, form: str) -> str:
    """``text`` in Unicode normalisation ``form`` ("NFC" or "NFD")."""
    if form == "NFC":
        return unicodedata.normalize("NFC", text)
    return unicodedata.normalize("NFD", text)


def _vietnamese(out: Path, params: _Params) -> list[EdgeCase]:
    """The same Vietnamese name in NFC (folder 1) and NFD (folder 2)."""
    data = _text_pdf([_page_text(params, "Hợp đồng")])
    cases: list[EdgeCase] = []
    for form, folder in (("NFC", "nfc"), ("NFD", "nfd")):
        name = _in_form("Hợp đồng thuê nhà mẫu.pdf", form)
        dir_name = _in_form("Thư mục tiếng Việt", form)
        path = _write(out / folder / dir_name / name, data)
        cases.append(EdgeCase(path, "indexed", pages=1))
    return cases


def _long_path(out: Path, params: _Params) -> list[EdgeCase]:
    folder = out / "long_path"
    level = 0
    while len(str(folder / _LONG_FILE_NAME)) <= LONG_PATH_MIN:
        level += 1
        folder = folder / f"{_LONG_SEGMENT} {level:02d}"
    path = _write(folder / _LONG_FILE_NAME, _text_pdf([_page_text(params, "Đường dẫn dài")]))
    return [EdgeCase(path, "indexed", pages=1)]


def _duplicates(out: Path, params: _Params) -> list[EdgeCase]:
    data = _text_pdf([_page_text(params, "Bản sao giống hệt")])
    first = _write(out / "duplicates" / "Bản sao 1.pdf", data)
    second = _write(out / "duplicates" / "copy" / "Bản sao 2.pdf", data)
    return [EdgeCase(first, "indexed", pages=1), EdgeCase(second, "indexed", pages=1)]


def _fake_text(out: Path, params: _Params) -> list[EdgeCase]:
    path = _write(out / "fake" / "Văn bản đổi tên.pdf", "Đây là văn bản thường.\n".encode())
    return [EdgeCase(path, "failed", FailureReason.FAKE_EXTENSION)]


def _fake_png(out: Path, params: _Params) -> list[EdgeCase]:
    buffer = io.BytesIO()
    Image.new("L", (64, 64), color=200).save(buffer, format="PNG")
    path = _write(out / "fake" / "Ảnh đổi tên.pdf", buffer.getvalue())
    return [EdgeCase(path, "failed", FailureReason.FAKE_EXTENSION)]


def _locked(out: Path, params: _Params) -> list[EdgeCase]:
    if sys.platform != "win32":
        return []  # byte-range locks are a Windows rule; other systems have no such case
    path = _write(out / "locked" / "Tệp đang khóa.pdf", _text_pdf([_page_text(params, "Khóa")]))
    return [EdgeCase(path, "failed", FailureReason.LOCKED, needs_lock=True)]


BUILDERS: tuple[Builder, ...] = (
    _encrypted,
    _corrupt,
    _zero_byte,
    _big_pages,
    _rotated,
    _mixed,
    _blank_scan,
    _vietnamese,
    _long_path,
    _duplicates,
    _fake_text,
    _fake_png,
    _locked,
)
