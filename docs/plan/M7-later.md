# M7 – Later formats

**Goal:** prove the plugin design by adding new formats without touching core code.
**Gate:** .xlsx plugin added; no file in `services/`, `index/` or `search/` changed except registration.
**Status:** Not started

## Tasks

- [x] **M7-T01 · .xlsx extractor**
  - **Files:** `src/docsearch/extractors/xlsx.py`, `tests/extractors/test_xlsx.py`
  - **Depends on:** M6-T11
  - **Do:** skill `docsearch-extractor`. openpyxl `read_only=True`, stream rows; unit = sheet (split large sheets into row blocks); numbers/dates through finance normalizer.
  - **Done when:** extractor tests and golden queries pass.
  - **Result:** 2026-12-05 – 2026-12-05 – xlsx extractor (visible sheets, split long, DD/MM/YYYY dates), registered with one line, *.xlsx in default globs, 9 golden queries pass; services/index/search untouched; D-059.

- [ ] **M7-T03 · Additional document / UI language (when requested)**
  - **Files:** `src/docsearch/text/languages/<code>/`, tessdata for the language, `gui/i18n/<code>.toml`, tests, golden queries
  - **Depends on:** M2-T03, M5-T02
  - **Do:** add one language pack (fold map, finance rules, legacy converters if any) and/or a UI catalog, following architecture §8. If the language has no spaces between words (th, zh, ja), first add a task to route it through trigram search.
  - **Done when:** no file in `services/`, `index/`, `search/` changed; golden queries for the language pass; UI key-parity test passes.
  - **Result:** _–_

- [ ] **M7-T02 · Format backlog review**
  - **Files:** `docs/roadmap.md`, `docs/plan/M7-later.md`
  - **Depends on:** M7-T01
  - **Do:** list candidate formats (e.g. .xls, .txt, .rtf, images) with demand from users; add tasks as needed.
  - **Done when:** backlog recorded here.
  - **Result:** _–_
