"""Original-layout preview of a synthetic .docx through real Word (M8-T14).

The document has a page break, so its second word is on the second page of Word's layout.
Skipped when Microsoft Word is not installed.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.index.migrate import open_migrated_index
from docsearch.platform.word_com import WordConverter
from docsearch.services.preview import PreviewService
from docsearch.services.preview_cache import PreviewCache
from docsearch.services.preview_layout import WordLayout
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

WORD_INSTALLED = WordConverter().is_available()
needs_word = pytest.mark.skipif(not WORD_INSTALLED, reason="Microsoft Word is not installed")
NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>"
)
RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/>'
    "</Relationships>"
)
DOCUMENT = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body>"
    "<w:p><w:r><w:t>alpha first page</w:t></w:r></w:p>"
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    "<w:p><w:r><w:t>gamma second page</w:t></w:r></w:p>"
    "</w:body></w:document>"
)


def _write_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", RELS)
        archive.writestr("word/document.xml", DOCUMENT)


@pytest.mark.windows
@needs_word
def test_word_layout_puts_the_match_on_its_page_with_a_highlight(tmp_path: Path) -> None:
    source = tmp_path / "layout_check.docx"
    _write_docx(source)
    conn = open_index(tmp_path)
    add_file(
        conn,
        source,
        kind=FileKind.DOCX,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(1, "alpha first page gamma second page")],
    )
    conn.close()
    service = PreviewService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
        word_layout=WordLayout(PreviewCache(tmp_path / "cache"), WordConverter()),
    )
    preview = service.preview(source, 1, ["gamma"])
    assert preview.layout_page == 2
    assert preview.layout_note is False
    assert len(preview.highlights) >= 1
