---
name: docsearch-extractor
description: Add or change a DocSearch file-type extractor plugin (PDF, .docx, .doc, .xlsx, or any new format) behind the Extractor protocol, with registration and tests, without touching core code.
---

<!-- Generated from .claude/skills/docsearch-extractor/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Add a file-type extractor plugin

Contract: `src/docsearch/extractors/base.py` (see architecture §3).

## Steps
1. **Sniffing** – make sure `scanning/sniff.py` maps the format's magic bytes to a `FileKind` (add the enum value in `domain/enums.py` if new; enum codes are stable).
2. **Module** – create `src/docsearch/extractors/<format>.py` with one class implementing `Extractor`:
   - `kind`, `unit_label` ("page" / "section" / "sheet").
   - `can_handle(path, sniffed)`.
   - `iter_pages(path)` – a **generator** yielding `ExtractedPage` one unit at a time. Never load all units into a list.
   - Open files only via `common.fs.open_readonly()`.
   - Convert text with `text.normalize.to_nfc()`; do **not** do search normalization here (the service does it).
   - Raise typed errors from `common.errors` (`EncryptedFileError`, `CorruptFileError`, …). No bare `except`.
   - External programs (Word, LibreOffice, Tesseract) only through `platform/` helpers, in a child process with a timeout.
3. **Register** – one line in `src/docsearch/extractors/__init__.py`. Nothing in `services/`, `index/`, `search/` may change.
4. **Test data** – generator in `src/docsearch_testkit/<format>_gen.py` producing files + ground truth JSON (skill `docsearch-test-data`).
5. **Tests** – `tests/extractors/test_<format>.py`:
   - exact text vs ground truth per unit,
   - unit numbering,
   - empty / corrupt / encrypted / fake-extension files raise the right error,
   - memory: a large generated file streams (no full load),
   - registry resolves the plugin from sniffed kind.
6. **Golden queries** – add queries for the format to `tests/fixtures/golden/generated.toml`.
7. **Docs** – architecture §2 package map + §7 if anything new; changelog; decision if unit definition is non-obvious (e.g. how sections are split).

8. **Existing tests** – tests that assume the old set of kinds or default file types (registry `kinds()`, `Settings` default globs, `INDEXED_SUFFIXES` in `tests/accuracy/golden_support.py`) must be updated in the same change; report each.

## Check
`git diff --stat` should show only: the new module, the registration line, enums/sniff (if new kind), testkit, tests, docs.
