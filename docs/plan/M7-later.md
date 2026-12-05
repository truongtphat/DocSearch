# M7 – Later formats

**Goal:** prove the plugin design by adding new formats without touching core code.
**Gate:** .xlsx plugin added; no file in `services/`, `index/` or `search/` changed except registration.
**Status:** Done (2026-12-05); extra languages are on request (D-060)

## Tasks

- [x] **M7-T01 · .xlsx extractor**
  - **Files:** `src/docsearch/extractors/xlsx.py`, `tests/extractors/test_xlsx.py`
  - **Depends on:** M6-T11
  - **Do:** skill `docsearch-extractor`. openpyxl `read_only=True`, stream rows; unit = sheet (split large sheets into row blocks); numbers/dates through finance normalizer.
  - **Done when:** extractor tests and golden queries pass.
  - **Result:** 2026-12-05 – 2026-12-05 – xlsx extractor (visible sheets, split long, DD/MM/YYYY dates), registered with one line, *.xlsx in default globs, 9 golden queries pass; services/index/search untouched; D-059.

- [x] **M7-T02 · Format backlog review**
  - **Files:** `docs/roadmap.md`, `docs/plan/M7-later.md`
  - **Depends on:** M7-T01
  - **Do:** list candidate formats (e.g. .xls, .txt, .rtf, images) with demand from users; add tasks as needed.
  - **Done when:** backlog recorded here.
  - **Result:** 2026-12-05 – 2026-12-05 – backlog recorded in M7-later.md (.xls, .csv/.txt, .rtf, images; e-invoice XML is 2.0); no core gap found in M7-T01.

## Format backlog (M7-T02, 2026-12-05)

No usage numbers for other formats exist yet (the owner survey counted PDF and Word only), so nothing below is scheduled; each item becomes a task when the owner asks for it. M7-T01 showed no gap in the plugin design: a new format needed one module, one registration line, a test-data generator and a default file-type entry; `services/`, `index/` and `search/` did not change.

| Candidate | Work needed | Notes |
| --- | --- | --- |
| `.xls` (old Excel) | extractor through Excel/LibreOffice conversion like `.doc` (reuse the `platform/` converters) | likely common in old finance folders; ask the owner how many |
| `.csv`, `.txt` | small plain-text extractor; one unit per block of lines; encoding detection (UTF-8, UTF-16, legacy Vietnamese code pages) | cheap; the legacy-font converters apply |
| `.rtf` | extractor through Word/LibreOffice conversion | rare |
| images (`.jpg`, `.png` phone photos) | route through the OCR pipeline as one-page scans | needs new sniff kinds; photos need deskew and perspective work (M3 preprocess) |
| `.xml` e-invoices | exact field reader | belongs to the 2.0 finance milestone, not M7 |
| extra document or UI language | one language pack and/or UI catalog per `docs/architecture.md` §8; written as a new task (next free ID) with its own brief when the owner asks; a language without spaces between words first needs trigram routing | on request |
| password-protected files | none; stays a reported failure | |

## Gate result (2026-12-05)

| Criterion | Measured | Pass |
| --- | --- | --- |
| `.xlsx` plugin added | `extractors/xlsx.py`, 35 extractor tests, 4 integration tests, 9 golden queries at recall 1.0 and page accuracy 1.0 | yes |
| No file in `services/`, `index/`, `search/` changed except registration | `git diff --stat` of those folders over M7-T01 is empty; the only core edits are the registration line in `extractors/__init__.py` and the default file types in `config/settings.py` | yes |
| `scripts/check.ps1` | CHECK OK | yes |
| Backlog recorded (M7-T02) | see "Format backlog" above | yes |
| Extra document / UI language | moved out of M7 into the backlog (D-060): starts only when the owner asks | n/a |

Retrospective: the first implementer dispatch stalled for 10 minutes without output and was re-dispatched with a "work in small steps" note; nothing to script. Skills still match the code; `docsearch-extractor` matched what M7-T01 needed (it did not mention that existing registry/default-glob tests must be updated, added to its notes below).
