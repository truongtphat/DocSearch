"""The user guides (M8-T15): same structure in both languages, pictures, names and privacy.

The guides are read from ``docs/``. Their button and label names must be the catalog texts, so a
renamed button fails here before a user reads a wrong name.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
VI_GUIDE = DOCS / "user-guide.vi.md"
EN_GUIDE = DOCS / "user-guide.md"
I18N = ROOT / "src" / "docsearch" / "gui" / "i18n"
README = ROOT / "README.md"
MAX_PICTURE_BYTES = 1_000_000
HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
IMAGE_LINK = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
BOLD = re.compile(r"\*\*([^*\n]+)\*\*")
# Labels that are not catalog texts: keyboard keys and the Qt wizard buttons (always English).
NOT_CATALOG = frozenset({"?", "Ctrl", "Ctrl+Alt+F", "Next >"})
MACHINE_PATH = re.compile(r"C:\\Users\\", re.IGNORECASE)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
INTERNAL_ID = re.compile(r"\bM\d+-T\d+\b|\bD-\d{3}\b")
# The guide is shown by QTextBrowser.setMarkdown (D-070): no raw HTML, no footnotes.
RAW_HTML = re.compile(r"</?[A-Za-z][^>\n]*>")
FOOTNOTE = re.compile(r"\[\^[^\]]+\]")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _catalog_values(language: str) -> list[str]:
    """Every text of one UI catalog, flattened to a list of strings."""
    data = tomllib.loads(_read(I18N / f"{language}.toml"))
    values: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for child in node.values():
                walk(child)
        elif isinstance(node, str):
            values.append(node)

    walk(data)
    return values


@pytest.fixture(scope="module")
def guides() -> dict[str, str]:
    return {"vi": _read(VI_GUIDE), "en": _read(EN_GUIDE)}


def test_both_guides_exist_and_are_not_empty() -> None:
    assert VI_GUIDE.is_file()
    assert EN_GUIDE.is_file()
    assert VI_GUIDE.stat().st_size > 0
    assert EN_GUIDE.stat().st_size > 0


def test_both_guides_have_the_same_numbered_sections_in_the_same_order(
    guides: dict[str, str],
) -> None:
    vi_numbers = [number for number, _title in HEADING.findall(guides["vi"])]
    en_numbers = [number for number, _title in HEADING.findall(guides["en"])]

    assert len(vi_numbers) == len(en_numbers) == 12
    assert vi_numbers == en_numbers
    assert vi_numbers == [str(n) for n in range(1, 13)]


def test_both_guides_have_the_same_number_of_second_level_headings(
    guides: dict[str, str],
) -> None:
    vi_count = len(re.findall(r"^## ", guides["vi"], re.MULTILINE))
    en_count = len(re.findall(r"^## ", guides["en"], re.MULTILINE))

    assert vi_count == en_count == 12


@pytest.mark.parametrize("language", ["vi", "en"])
def test_every_picture_link_resolves_to_a_small_png(guides: dict[str, str], language: str) -> None:
    links = IMAGE_LINK.findall(guides[language])

    assert links, "the guide should show at least one picture"
    for link in links:
        picture = DOCS / link
        assert picture.is_file(), f"picture link does not resolve: {link}"
        assert picture.suffix == ".png"
        assert picture.stat().st_size < MAX_PICTURE_BYTES, f"picture too large: {link}"


@pytest.mark.parametrize("language", ["vi", "en"])
def test_bold_labels_are_catalog_texts_of_the_same_language(
    guides: dict[str, str], language: str
) -> None:
    catalog = _catalog_values(language)
    labels = {label for label in BOLD.findall(guides[language]) if label not in NOT_CATALOG}

    unknown = sorted(label for label in labels if not any(label in text for text in catalog))

    assert unknown == []


@pytest.mark.parametrize("language", ["vi", "en"])
def test_guide_has_no_machine_path_email_or_internal_id(
    guides: dict[str, str], language: str
) -> None:
    text = guides[language]

    assert MACHINE_PATH.search(text) is None
    assert EMAIL.search(text) is None
    assert INTERNAL_ID.search(text) is None


def test_readme_links_both_guides() -> None:
    readme = _read(README)

    assert "(docs/user-guide.vi.md)" in readme
    assert "(docs/user-guide.md)" in readme


@pytest.mark.parametrize("language", ["vi", "en"])
def test_guide_uses_only_markdown_the_help_window_renders(
    guides: dict[str, str], language: str
) -> None:
    text = guides[language]

    assert RAW_HTML.search(text) is None
    assert FOOTNOTE.search(text) is None
