"""XLSX test-data generator: workbooks written with openpyxl and exact per-unit ground truth.

Each file is written in normal mode (openpyxl), so no cached formula results exist: a formula
cell is written as a formula and has no cached value. The truth of a file is computed here,
from the rows the generator wrote, with its own copy of the cell rules (see ``render_cell``)
and of the unit rules (one unit per visible sheet, title first, rows joined by newlines, a
sheet over 4000 characters cut at row boundaries). It never calls the extractor.

Text is fictional (``corpus``) or fixed Vietnamese words; each file has a ``.truth.json``
sidecar. The fixed file names are what ``generated.toml`` refers to.
"""

from __future__ import annotations

import datetime as dt
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from docsearch_testkit import corpus
from docsearch_testkit.truth import TruthFile, TruthUnit, write_truth

MAX_UNIT_CHARS = 4000
ERROR_VALUES = frozenset({"#N/A", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#NULL!"})
DATE_FORMAT = "DD/MM/YYYY"
DATETIME_FORMAT = "DD/MM/YYYY HH:MM"
TIME_FORMAT = "HH:MM:SS"
LONG_SHEET_ROWS = 400
FIXED_TITLE = "Sổ quỹ tháng ba"
FIXED_LONG_ROW = "Kho Bình Dương tồn đầu kỳ"


@dataclass(frozen=True)
class SheetSpec:
    """One worksheet to write: title, visibility state and rows of Python values."""

    title: str
    rows: tuple[tuple[object, ...], ...]
    state: str = "visible"  # "visible", "hidden" or "veryHidden"


def render_cell(value: object) -> str | None:
    """Expected text of one cell (generator copy of the rules; not the extractor's code).

    Strings: trailing spaces removed; error values and formulas (text starting with ``=``)
    are skipped. Booleans: TRUE/FALSE. Integers: digits. Whole floats: digits; other floats:
    ``repr``. Dates: DD/MM/YYYY, with the time added when it is not midnight. Times: HH:MM:SS.
    Empty cells are skipped.
    """
    if value is None or isinstance(value, bool | str | int | float):
        return _scalar_render(value)
    return _temporal_render(value)


def _scalar_render(value: object) -> str | None:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, str):
        if value in ERROR_VALUES or value.startswith("="):
            return None
        return value.rstrip(" ") or None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and math.isfinite(value):
        return str(int(value)) if value.is_integer() else repr(value)
    return None


def _temporal_render(value: object) -> str | None:
    if isinstance(value, dt.datetime):
        day = f"{value.day:02d}/{value.month:02d}/{value.year:04d}"
        if value.time() == dt.time():
            return day
        return f"{day} {value.hour:02d}:{value.minute:02d}"
    if isinstance(value, dt.date):
        return f"{value.day:02d}/{value.month:02d}/{value.year:04d}"
    if isinstance(value, dt.time):
        return f"{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    raise TypeError(f"generator does not write {type(value).__name__}")


def sheet_unit_texts(spec: SheetSpec) -> list[str]:
    """Unit texts of one visible sheet: title, then one line per row with text, split greedily."""
    lines = [line for line in (_row_line(row) for row in spec.rows) if line]
    if not lines:
        return []
    return _split_greedy([spec.title, *lines])


def _row_line(row: Sequence[object]) -> str | None:
    cells = [text for text in (render_cell(value) for value in row) if text is not None]
    return "\t".join(cells) if cells else None


def _split_greedy(lines: list[str]) -> list[str]:
    """Pack whole lines into units of at most MAX_UNIT_CHARS characters (joined by newlines)."""
    units: list[str] = []
    current: list[str] = []
    size = 0
    for line in lines:
        extra = len(line) + (1 if current else 0)
        if current and size + extra > MAX_UNIT_CHARS:
            units.append("\n".join(current))
            current, size = [], 0
            extra = len(line)
        current.append(line)
        size += extra
    if current:
        units.append("\n".join(current))
    return units


def truth_units(sheets: Sequence[SheetSpec]) -> tuple[TruthUnit, ...]:
    """Consecutive truth units over the visible sheets, in workbook order."""
    texts = [text for spec in sheets if spec.state == "visible" for text in sheet_unit_texts(spec)]
    return tuple(TruthUnit(number=n, text=text) for n, text in enumerate(texts, start=1))


def write_workbook(path: Path, sheets: Sequence[SheetSpec]) -> None:
    """Write the sheets with openpyxl (normal mode). Formulas are written without a cache."""
    book = Workbook()
    for spec in sheets:
        sheet = book.create_sheet(spec.title)
        sheet.sheet_state = spec.state
        _fill(sheet, spec.rows)
    book.remove(book.worksheets[0])  # the default sheet created by Workbook()
    book.save(path)


def _fill(sheet: Worksheet, rows: Sequence[Sequence[object]]) -> None:
    for row_index, row in enumerate(rows, start=1):
        for column_index, value in enumerate(row, start=1):
            if value is None:
                continue
            cell = sheet.cell(row=row_index, column=column_index, value=value)
            if isinstance(value, dt.datetime) and value.time() != dt.time():
                cell.number_format = DATETIME_FORMAT
            elif isinstance(value, dt.datetime | dt.date):
                cell.number_format = DATE_FORMAT
            elif isinstance(value, dt.time):
                cell.number_format = TIME_FORMAT


def _money_sheet(rng: random.Random) -> SheetSpec:
    amount = rng.randint(100_000, 9_000_000)
    rows: tuple[tuple[object, ...], ...] = (
        ("STT", "Khoản mục", "Số tiền", "Ngày", "Đã thu", "Ghi chú"),
        (1, "Thu tiền bán hàng", 1250000, dt.datetime(2024, 3, 5), True, "Đại lý Mẫu   "),
        (2, "Chi phí vận chuyển", 2.5, dt.date(2024, 3, 9), False, None),
        (3, "Thuế giá trị gia tăng", 1500000.0, dt.datetime(2024, 3, 12, 14, 45), False, "Ký"),
        (4, "Lãi suất", 0.075, None, None, "Hợp đồng số 7"),
        (5, "Đơn giá", "#N/A", None, None, None),
        (6, "Tổng cộng", "=SUM(C2:C5)", None, None, None),
        (7, "Số dư ngẫu nhiên", amount, None, None, corpus.company_name(rng)),
    )
    return SheetSpec(FIXED_TITLE, rows)


def _other_sheets(rng: random.Random) -> list[SheetSpec]:
    return [
        SheetSpec("Ẩn", (("bí mật ẩn một",),), state="hidden"),
        SheetSpec("Trống", ()),
        SheetSpec(
            "Chi tiết",
            (
                ("Mã", "Thời điểm", "Giờ"),
                ("TT-01", dt.datetime(2024, 3, 5, 0, 0), dt.time(9, 30, 15)),
                ("TT-02", dt.datetime(2024, 11, 20, 8, 5), dt.time(17, 0)),
                ("TT-03", corpus.person_name(rng), None),
            ),
        ),
        SheetSpec("Rất ẩn", (("bí mật ẩn hai",),), state="veryHidden"),
    ]


def _long_sheet(rng: random.Random) -> SheetSpec:
    rows: list[tuple[object, ...]] = [("Dòng", "Đơn vị", "Số lượng", "Ghi chú")]
    rows.append((0, FIXED_LONG_ROW, 12, None))
    for number in range(1, LONG_SHEET_ROWS + 1):
        rows.append(
            (
                f"Dòng {number:03d}",
                corpus.company_name(rng),
                rng.randint(1, 500),
                corpus.address(rng),
            )
        )
    return SheetSpec("Danh sách dài", tuple(rows))


def _formula_sheet() -> SheetSpec:
    return SheetSpec(
        "Công thức",
        (
            ("Thành phần", "Giá trị"),
            ("Cột A", 4),
            ("Cột B", "=A2*2"),
            ("Ghi chú", "Ô công thức không có kết quả lưu"),
        ),
    )


def build_sheets(seed: int) -> dict[str, list[SheetSpec]]:
    """Specs of the fixed file set, keyed by file name (deterministic for a seed)."""
    rng = random.Random(seed)
    money = [_money_sheet(rng), *_other_sheets(rng)]
    return {
        "01_so_quy.xlsx": money,
        "02_danh_sach_dai.xlsx": [_long_sheet(rng), SheetSpec("Ghi chú", (("Xuất ngày",),))],
        "03_cong_thuc.xlsx": [_formula_sheet()],
    }


def generate_xlsx_set(out_dir: Path, seed: int = 1) -> list[Path]:
    """Write the fixed workbooks with truth sidecars under ``out_dir``; return sorted paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for index, (name, sheets) in enumerate(build_sheets(seed).items()):
        path = out_dir / name
        write_workbook(path, sheets)
        truth = TruthFile(
            file=name,
            kind="xlsx",
            units=truth_units(sheets),
            seed=seed * 1000 + index,
        )
        write_truth(path, truth)
        written.append(path)
    return sorted(written)
