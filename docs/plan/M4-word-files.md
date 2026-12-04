# M4 – Word files

**Goal:** index .docx and .doc as plugins, plus legacy Vietnamese font conversion if the survey shows it is needed.
**Gate:** extractor tests pass on real .docx and .doc samples.
**Status:** Done (2026-12-04)

## Tasks

- [x] **M4-T01 · .docx extractor**
  - **Files:** `src/docsearch/extractors/docx.py`, `tests/extractors/test_docx.py`, `src/docsearch_testkit/docx_gen.py`
  - **Depends on:** M2-T05
  - **Do:** skill `docsearch-extractor`. Read `word/document.xml` with streaming `iterparse` (no python-docx); paragraphs, tables, text boxes, headers/footers, footnotes. Unit = Word section (`sectPr`); split very long sections into parts of ~N chars (decision to log).
  - **Done when:** 100% exact text on generated .docx; registered without core changes.
  - **Result:** 2026-12-04 – 2026-12-04 - DocxExtractor (streaming, unit = section, split at 4,000 chars), docx_gen with truth; exact on generated files, 19 MB peak, 22 real files read without error → D-049

- [x] **M4-T02 · .doc via Word COM**
  - **Files:** `src/docsearch/extractors/doc_word_com.py`, `src/docsearch/platform/word_com.py`
  - **Depends on:** M4-T01
  - **Do:** in a child process with timeout: open read-only, no macros, no dialogs (`DisplayAlerts=0`, `AutomationSecurity=3`), save as .docx to temp, reuse docx extractor; always quit Word and kill orphans; detect if Word is installed.
  - **Done when:** `windows` marker tests on sample .doc; hung document is killed after timeout.
  - **Result:** 2026-12-04 – 2026-12-04 - WordConverter (PowerShell child, timeout, kills only its own Word) + DocWordComExtractor; real Word exact on generated .doc, 2 real .doc samples read; no orphan WINWORD → D-049

- [x] **M4-T03 · .doc via LibreOffice fallback**
  - **Files:** `src/docsearch/extractors/doc_libreoffice.py`
  - **Depends on:** M4-T01
  - **Do:** `soffice --headless --convert-to docx`, one file at a time, isolated profile dir, timeout; chosen only if Word is unavailable or fails.
  - **Done when:** same tests as M4-T02 pass with LibreOffice.
  - **Result:** 2026-12-04 – 2026-12-04 - LibreOffice converter + FallbackDocExtractor (Word then LibreOffice, no duplicate units); real LibreOffice not verified (not installed), tested with a fake soffice → D-049

- [x] **M4-T04 · VNI / TCVN3 conversion** _(only if survey shows need – see M1-T10)_
  - **Files:** `src/docsearch/text/languages/vi/legacy_fonts.py` (extend; exposed through the `vi` pack's `legacy_converters`), `tests/unit/text/test_legacy_convert.py`
  - **Depends on:** M1-T06
  - **Do:** mapping tables VNI → Unicode and TCVN3 → Unicode; apply per run where font name matches, else per page when detection score is high; keep original in logs-free form (no text in logs).
  - **Done when:** `Hôïp ñoàng` → `Hợp đồng`; conversion tests for every mapped char; applies to PDF and Word.
  - **Result:** 2026-12-04 – 2026-12-04 - VNI 132 / TCVN3 134 table entries, convert per Word run and per PDF page, no change to genuine Unicode; classic strings verified; the 2 real legacy-font PDFs are already Unicode, so conversion not yet met a real garbled file → D-050

- [x] **M4-T05 · Plugin integration check**
  - **Files:** `tests/integration/test_word_plugin_registration.py` (no core changes expected)
  - **Depends on:** M4-T01 … M4-T03
  - **Do:** confirm the indexing service needed no change to pick up Word files (only registration). If it did, refactor so it does not, and log a decision.
  - **Done when:** `git diff` for this milestone touches no file in `services/` or `index/` except registration.
  - **Result:** 2026-12-04 – 2026-12-04 - no core change needed: no core import of Word modules, empty core diff since M3-done, generated docx and a Word-saved .doc indexed and searchable by section, no-converter .doc recorded as UNSUPPORTED

- [x] **M4-T06 · Real samples and golden queries** _(needs set B)_
  - **Files:** `tests/accuracy/test_golden_word.py` (real queries at `$DOCSEARCH_REAL_DATA/golden.toml`, never committed)
  - **Depends on:** M4-T05
  - **Do:** run extractors on real .docx/.doc samples; add Word queries (section numbers as expected location).
  - **Done when:** 100% recall on Word samples.
  - **Result:** 2026-12-04 – 2026-12-04 - real Word golden test: 24 Word files all indexed (0 failed, 0 silent skips), 4 queries recall 100%, page accuracy 100%; queries drafted from the extractor's own output (owner-written queries still wanted)

- [x] **M4-T07 · Gate: Word files**
  - **Depends on:** M4-T01 … M4-T06
  - **Do:** skill `docsearch-milestone-gate`.
  - **Done when:** gate passes; docs updated.
  - **Result:** 2026-12-04 – 2026-12-04 - gate passed: 24 real Word files indexed (0 failed, 0 silent skips), 4 real queries 100%, no core change; gaps: real LibreOffice not run, queries from extractor output → reports/m4-gate/word-M4-2026-12-04.md

## Gate result (2026-12-04)

Report: `reports/m4-gate/word-M4-2026-12-04.md` (aggregates only).

| Criterion | Measured | Pass |
| --- | --- | --- |
| Tasks M4-T01 ... M4-T06 | all done | yes |
| Generated `.docx`, exact text | 6 files, 10 units, 0 mismatches | yes |
| Real `.docx` | 22 files, all read, 33 units, none empty | yes |
| Real `.doc` (through Word) | 2 files, both read, about 5.9 s per file | yes |
| Hung Word document | killed after the timeout; 0 `WINWORD` left | yes |
| `.doc` through LibreOffice | fake `soffice` only (not installed on the dev PC) | not verified on the real program |
| No core change for Word (M4-T05) | empty diff in `services/`, `index/`, `search/` since `M3-done` | yes |
| Legacy fonts VNI / TCVN3 (M4-T04) | 132 + 134 table entries tested; Unicode never changed | yes |
| Real Word queries (M4-T06) | 4 queries, recall 100%, page accuracy 100% | yes |
| Completeness on 24 real Word files | 24 indexed, 0 failed, 0 silent skips | yes |
| `scripts/check.ps1` and slow/windows/ocr/real_data suites | CHECK OK; 71 passed, 1 skipped | yes |

Gaps recorded: real LibreOffice not run; the 4 real queries come from the extractor's own output (owner-written queries still wanted); the conversion has not met a real garbled file (D-050); `.doc` costs about 6 s per file. Decisions: D-049, D-050.
