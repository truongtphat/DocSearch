# Decision log

Every design choice, deviation from the plan, or setting chosen by measurement gets an entry. Newest at the bottom. Never edit an accepted entry's decision – add a new entry that supersedes it.

Template:

```markdown
## D-NNN · Title
- **Date:** YYYY-MM-DD · **Status:** Proposed | Accepted | Superseded by D-NNN
- **Context:** why a decision was needed.
- **Decision:** what was chosen.
- **Consequences:** what changes (files, tasks, requirements).
```

---

## D-001 · Project bootstrap moves into M0
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** the requirements put project structure in M1, but the M0 test harness needs a package, tooling and import rules to live in.
- **Decision:** repository bootstrap, layered skeleton and common utilities are M0-T01…T05. M1 keeps config, walker and survey.
- **Consequences:** M0 is larger; M1 starts on a ready skeleton.

## D-002 · Default OCR mode
- **Date:** 2026-12-03 · **Status:** Proposed (needs owner confirmation)
- **Context:** open decision in requirements.
- **Decision:** `index-only` by default; searchable copies on demand from the desktop app.
- **Consequences:** lowest disk use; `index+copy` stays available in settings.

## D-003 · Layered architecture with plugin registries
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** the tool must grow (new file types, OCR engines, a GUI on top of the CLI) without rewrites.
- **Decision:** layers cli/gui → services → infrastructure → core, enforced by import-linter; file types, OCR engines and preprocess steps are plugins behind protocols. See [architecture.md](architecture.md).
- **Consequences:** CLI and GUI share one service API, so results are identical by construction.

## D-004 · Offset-preserving normalization
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** search runs on accent-free text but snippets must show original accents with correct highlights.
- **Decision:** `text_search` is a 1-char-for-1-char mapping of NFC `text_original`; finance canonical tokens go into a separate `extra_tokens` column.
- **Consequences:** highlight offsets map directly; normalizer has a property test for equal length.

## D-005 · Python 3.12 for development and packaging
- **Date:** 2026-12-03 · **Status:** Proposed (owner must install 3.12)
- **Context:** the dev machine only has Python 3.14. Requirements specify 3.12; PySide6 and PyInstaller support for 3.14 is newer and less proven.
- **Decision:** `requires-python = ">=3.12,<3.13"`; venv created with `py -3.12`. M0-T01 stops as blocked if 3.12 is missing.
- **Consequences:** owner runs `winget install Python.Python.3.12` once. Revisit when all dependencies are stable on a newer version.

## D-006 · Sonnet orchestrator + Haiku implementer workflow, resumable state
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** work must survive the laptop being turned off, and tasks are executed by Haiku, which needs explicit instructions and independent review.
- **Decision:** Sonnet (`docsearch-phase`) writes per-task briefs, dispatches the `docsearch-implementer` agent (Haiku), reviews with a fixed checklist, runs up to 3 fix rounds, then ticks, documents and commits each task locally. `docs/plan/STATE.md` is rewritten at every stage change; `docsearch-resume` rebuilds state from STATE + git and re-verifies in-flight work. Briefs for a milestone are written when it starts (M0 written now).
- **Consequences:** only the orchestrator edits plan/STATE/decisions/changelog; one local git commit per task gives clean resume points.

## D-007 · Accuracy oracle independent of the engine
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** if the golden-list generator used the same normalizer as the search engine, a normalizer bug would be invisible.
- **Decision:** `docsearch_testkit.golden_gen` has its own folding (`fold`); the shipped `accuracy` package never imports engine packages.
- **Consequences:** small intentional duplication, documented in both modules.

## D-008 · Public repository: no sensitive data
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** the project will be pushed to a public GitHub repo; the tool processes confidential finance documents.
- **Decision:** real documents, their text, real queries, real paths and staff names never enter the repo (`$DOCSEARCH_REAL_DATA`, `reports/real/` outside/ignored); committed docs hold aggregates only; synthetic data is fictional with checksum-failing tax codes; office files, DBs and logs are git-ignored; new task M0-T12 adds a hygiene scan (emails, personal paths, secrets, documents, valid MSTs) to check.ps1 plus a pre-commit hook.
- **Consequences:** M1-T10, M2-T13, M3-T05, M4-T06, M5-T12 adjusted; M0-T12 runs right after M0-T01.

## D-009 · Licence: MIT source, PyMuPDF is AGPL
- **Date:** 2026-12-03 · **Status:** Proposed (owner to confirm)
- **Context:** the GitHub repo was created with an MIT licence. PyMuPDF (core dependency) is AGPL-3.0. MIT code may be combined with AGPL code, but a distributed build that bundles PyMuPDF is covered by the AGPL as a whole.
- **Decision:** keep MIT for this repo's source; the installer/binary is distributed under AGPL-3.0 terms (source is public, which satisfies the source-offer duty); add `THIRD_PARTY_NOTICES.md` (PyMuPDF AGPL-3.0, Tesseract + tessdata Apache-2.0, Qt/PySide6 LGPL-3.0) and a README note in M6-T09. Alternative: relicense the whole repo AGPL-3.0 for simplicity. Not legal advice.
- **Consequences:** M6-T09 must ship notices and licence texts with the installer.

## D-010 · Push to GitHub after each milestone
- **Date:** 2026-12-03 · **Status:** Accepted (owner instruction)
- **Context:** owner wants work published when a phase is done.
- **Decision:** per-task commits stay local; after a milestone gate passes the orchestrator tags `<M>-done` and pushes `main` to `origin`, only after the safety steps in `docsearch-phase` §3a (clean tree, checks + hygiene green, fast-forward only, no-reply author emails, leak review). Never force-push; stop and ask if the remote has diverged.
- **Consequences:** new STATE stage `pushing`; resume can retry a failed push.

## D-011 · Languages are plugins (only vi + en now)
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** owner wants to add languages in the future, not now.
- **Decision:** document-language rules (OCR code, 1:1 fold map, finance rules, legacy encodings, segmentation flag) live in `text/languages/<code>/` packs behind a `LanguagePack` protocol; UI languages are separate key-based catalogs `gui/i18n/<code>.toml`; project docs stay English with `docs/i18n/<lang>/` reserved for later translations. Only `vi` and `en` are built.
- **Consequences (D-011):** M1-T01 (config `languages`, `ui_language`), M1-T06 and M4-T04 (VNI/TCVN3 in `vi` pack), M2-T03 (packs + normalizer), M2-T04 (finance rules per pack), M3-T01 (OCR language string from packs), M5-T02 (N catalogs), new backlog task M7-T03.

## D-012 · Skills for repeatable work; harness tools live inside skills
- **Date:** 2026-12-03 · **Status:** Accepted (owner requirement)
- **Context:** the owner wants anything repeatable during implementation packed into skills and maintained, with harness tools belonging to the skill rather than being re-done by hand.
- **Decision:** skill policy in CLAUDE.md; skills use the layout `SKILL.md` + `scripts/` + `tests/` (+ `references/`); scripts are stdlib-only, offline, typed and tested, and `scripts/check.ps1` lints, type-checks and tests them; the orchestrator looks for skill candidates at every task close and gate retrospective, and updates affected skills in the same change. New skill `docsearch-skill-authoring`; new task M0-T13 builds the first workflow tools (`plan_tool`, `state_tool`, `prepush_check`, `skill_lint`).
- **Consequences:** M0-T01 check script covers `.claude/skills`; M0-T05 network ban covers skill scripts; M0 gate depends on M0-T13.

## D-013 · Product roadmap; AI is local, optional and cited
- **Date:** 2026-12-03 · **Status:** Accepted; cloud clause superseded by D-014
- **Context:** the owner wants a roadmap toward AI-assisted features for small finance/accounting teams with limited budget and hardware, extensible by others, with high accuracy and security – while the requirements promise 100% offline operation.
- **Decision:** roadmap in `docs/roadmap.md`: 2.0 structured finance data and checks (M8–M9, rule-based, e-invoice XML first), 3.0 local AI (M10–M11), 4.0 small teams and plugin ecosystem (M12–M13). AI runs locally on CPU from an optional, offline-installed model pack (< 3 GB extra RAM, only while in use); every AI statement must cite file and page or abstain; numbers come from validated extracted data. The core product never includes a cloud connector; any future cloud plugin would be third-party, opt-in, and outside the core distribution.
- **Consequences:** future milestones keep the offline/privacy guards (network-ban test, firewall rule); AI features require golden sets for citation correctness and unsupported-claim rate before release.

## D-014 · Optional cloud AI only through a local privacy gateway
- **Date:** 2026-12-03 · **Status:** Accepted (owner requirement); a user's own agent using the CLI: see D-081
- **Context:** the owner allows local AI or cloud AI, provided sensitive data is hidden before anything reaches a cloud AI.
- **Decision:** local AI stays the default. Cloud AI (roadmap M12) is a separate optional package `docsearch_cloud`, off by default and lockable off by IT. All text goes through `docsearch.privacy`: detect sensitive data (MST, ID, account, phone, email, invoice/contract numbers, names, companies, addresses, file names; amounts optional), replace with consistent placeholders, send only minimum snippets, user previews and approves the exact payload, answers restored locally, fail closed, encrypted local audit log of redacted payloads. Providers accept only a gateway-created `RedactedPayload`. Gates: zero structured-ID leaks, ≥ 99% recall for names/companies/addresses, canary leak tests with a fake transport.
- **Consequences:** requirements privacy section amended with this single exception; roadmap 3.0 is now M10–M12 and 4.0 M13–M14 (later renumbered by D-015); architecture §9 reserves the design; the network-ban test keeps covering the core and exempts only `docsearch_cloud`.

## D-015 · DocSearch as a harness for AI agents (MCP tool server + built-in agent)
- **Date:** 2026-12-03 · **Status:** Accepted (owner direction); partly superseded by D-086 (MCP server first, as M12, without the gateway)
- **Context:** the search engine, validated finance data and privacy gateway are exactly what AI agents need to work with company documents; the owner wants to position DocSearch as an agent harness.
- **Decision:** roadmap 4.0 = M13 local MCP tool server (stdio only, read-only narrow tools, opaque ids, privacy gateway on by default, per-client approval, folder collections, untrusted-content labelling, audit log, injection corpus gate) and M14 built-in finance agent (workflow recipes first, autonomy only where tested; local model default, cloud only via gateway; when Claude is the cloud provider, the SDK tool runner limited to DocSearch tools – no shell/file-write/web tools). Teams and ecosystem move to 5.0 (M15–M16). Agent tools are a third interface over `services`, like CLI and GUI.
- **Consequences:** requirements Interfaces row mentions the future agent interfaces; architecture §10 reserves `docsearch.agent_tools`, `docsearch.workflows`, separate `docsearch_mcp`; plugin interfaces include agent tools and workflow recipes.

## D-016 · Commits from recorded manifests; one-command commit and push skill
- **Date:** 2026-12-03 · **Status:** Accepted (owner requirement)
- **Context:** finding changed files at commit time means scanning the repo and running many commands – slow, costly, and error-prone. The owner wants commit and push packed into a skill with high accuracy.
- **Decision:** the implementer records every created/modified/deleted file in the `## Files` manifest of its progress file as it works; the orchestrator records its own non-doc changes with `add-files`. Skill `docsearch-commit` (`commit_tool.py`) commits a task with one command (manifest vs a single `git status`, exact `git add -- <paths>`, ledger entry in `docs/plan/changes/<M>.md`, hygiene pre-commit hook) and pushes a milestone with one command (all safety checks, tag, push, never force). Built in M0-T13; manual fallback documented until then. Replaces the separate `prepush_check.py` idea.
- **Consequences:** `docsearch-phase` close and push steps, `docsearch-resume`, review checklist, implementer rules, CLAUDE.md, plan README and M0-T13 updated; STATE gains `Last committed task`.


## D-017 · Golden query format: required author, extra categories, rarity threshold
- **Date:** 2026-12-03 · **Status:** Accepted (implementation detail found in M0-T08)
- **Context:** the golden-list loader and generator needed choices the brief left open.
- **Decision:** `author` is required in the golden TOML (`generated` for generated queries, `P1`… for staff). Categories `number`, `line_break` and `table` were added to the required list because the requirements name them. The generator's rare-word threshold is `MAX_WORD_LOCATIONS = 10` because set A repeats its vocabulary. The generator's oracle is independent of `docsearch.text` (own folding), enforced by test and import-linter.
- **Consequences:** `tests/fixtures/golden/schema.md` documents the format; line-break queries are limited to the four hyphen-split templates of set A.


## D-018 · Accuracy metrics: whole-file golden expectations cover any page
- **Date:** 2026-12-03 · **Status:** Accepted (found in M0-T09)
- **Context:** the golden format allows `page` to be omitted (e.g. code queries expected anywhere in a file); strict (file, page) equality would make those queries unsatisfiable.
- **Decision:** an expectation or `must_not` without `page` matches any returned page of that file. Page accuracy counts only expectations that name a page. Empty aggregates score 1.0 with count 0. A file both indexed and failed counts as indexed for completeness.
- **Consequences:** `docsearch.accuracy.metrics` implements these rules; its fold helper is temporary until M2-T03.


## D-019 · Harness baseline searcher normalises number, date and code formats
- **Date:** 2026-12-03 · **Status:** Accepted (found at the M0 gate)
- **Context:** the brief called the baseline a naive folded-substring search that must score 100%. Measured: a plain substring search misses 22 of 93 golden queries (money, date, code and line-break variants) by design of the golden list.
- **Decision:** the baseline also matches on a canonical form (dates to ISO, amount separators removed, spaces/dashes removed). It is a normalising reference search, not a naive one. Generator, oracle, metrics and targets were not changed.
- **Consequences:** M2+ must meet 100% on the same format variants with the real normalisers; the lossy searcher still proves the harness catches regressions.



## D-020 · PDF classifier: visible text from text traces; repaired PDFs count as corrupt
- **Date:** 2026-12-03 · **Status:** Accepted (found in M1-T05); revisit at the M1 gate
- **Context:** `get_text()` also returns invisible (render mode 3) text, so it cannot give "visible text only". MuPDF silently repairs truncated or broken-xref PDFs (`is_repaired`), and truncated files lose their later pages.
- **Decision:** the classifier builds page text from text-trace spans that are not render mode 3 (no spaces are inserted between glyphs lacking a space character; fine for counting and legacy-font detection, not for search). Any repaired PDF raises `CorruptFileError`.
- **Consequences:** the survey may count readable PDFs with a damaged xref as `corrupt`. M1-T10 compares the corrupt share with expectations; if it is large, split repaired-but-complete files out (e.g. compare page count with the trailer) before M2 indexing relies on this rule. The M2 PDF extractor must not reuse the classifier's text.

## D-021 · M1 gate closed without the real-folder survey; requirement defaults stand
- **Date:** 2026-12-03 · **Status:** Accepted (provisional until the owner runs the survey)
- **Context:** M1-T10 needs the survey run on the owner's real folder. The owner asked to continue autonomously; the real data is not available to this session.
- **Decision:** the gate closes on the synthetic survey (all M1 checks green). Until real numbers exist the requirement defaults stay: legacy-font (VNI/TCVN3) conversion stays scheduled (M4-T04 kept), OCR runs with 2 workers in index-only mode (D-002), `.doc` uses Word COM with a LibreOffice fallback, and the D-020 corrupt rule stays. `docs/survey-results.md` is a template with no numbers.
- **Consequences:** when the owner runs `docsearch survey <folder> --aggregate-only --out reports/real/survey.md`, fill in `docs/survey-results.md` with aggregates only and re-check these defaults and D-020 (a large corrupt share means splitting repaired-but-complete PDFs). Any change gets its own decision.

## D-022 · Index schema details (M2-T01)
- **Date:** 2026-12-03 · **Status:** Accepted
- **Context:** the plan fixed the tables but not column types or sync mechanism.
- **Decision:** timestamps are ISO-8601 UTC text; FTS5 external-content tables are synced by triggers; `state`/`kind` carry no CHECK; `failures.path` is unique; migrations contain no transaction statements.
- **Consequences:** adding a state or kind needs no migration; tables for M3 (`ocr_jobs`, `pages_tri`) arrive as 0002+.

## D-023 · Repository and unit-of-work details (M2-T02)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** `UnitOfWork` uses `BEGIN IMMEDIATE`, refuses nesting (`TransactionError`) and rolls back on any exception or failed commit. `removed_files.pages` is zlib-compressed JSON (`index/codec.py`). `failures.retry_count` is 0 on first record and +1 per repeat. `FileRepository.iter_by_root` streams in keyset batches so rows can be updated while iterating. `FileRepository.ensure_root` creates roots. `runs` has no `touched` column, so `RunSummary.touched` is not stored.
- **Consequences:** M2-T07/T08 use these repositories only; no SQL outside `index/`.

## D-024 · Normalizer order and `--exact` (M2-T03)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** the normalizer works one character at a time (strip marks, lower-case, apply pack fold map), so output length equals NFC input length. `--exact` keeps accents but stays case-insensitive. The `vi` pack's `legacy_converters` is empty until M4-T04; the `finance` rules attribute is added to the protocol and both packs in M2-T04. Packs are enabled at startup via `builtin_registry().enabled(settings.languages)` then `Normalizer(packs)`.
- **Consequences:** offsets found in `text_search` map 1:1 onto the NFC original (D-004).

## D-025 · Finance token rules (M2-T04)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** rules come from each pack's `FinanceRules` (`decimal_sep`, `thousands_sep`, `date_order`, `currency_words`, `code_labels`; separators `.`, `,`, `'` only). A single separator plus exactly 3 digits is thousands only if it is the first pack's thousands separator and the integer part has at most 3 digits (`1.500` is `amt1500` with `vi` first, `amt1p5` with `en` first). The first enabled pack decides ambiguous dates (`03/04/2024`); a number that does not fit it is read by the next pack. Amounts are emitted when grouped, followed by a currency word, or with 4+ integer digits; fractions are `amt<int>p<digits>`. Dates need a 4-digit year and one separator kind; invalid calendar dates give no token and are masked. Codes are digit groups after a pack label (MST, invoice no, …), compacted; no label, no token. API: `FinanceTokenizer(packs).tokens(text)` / `.extra_tokens(text)` used at index and query time.
- **Consequences:** plain numbers like `2024` in text produce `amt2024`; M2-T09 decides how queries use these tokens.

## D-026 · Extractor registry is an injectable class (M2-T05)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** `ExtractorRegistry` is built from a list (`builtin_extractors()`), not a module-level `register_extractor()`, because global mutable state is forbidden. Several extractors may share a kind: the first whose `can_handle` accepts wins. An unknown or declined kind raises `UnsupportedFileError`; the indexing service (M2-T08) maps it to `FailureReason.UNSUPPORTED`.
- **Consequences:** adding a file type = new module + one line in `builtin_extractors()`; architecture §3 and §7 updated.

## D-027 · PDF extractor: hyphen joins, mixed pages, set A truth (M2-T06)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the plan requires de-hyphenating line breaks and 100% exact text against set A, but the old truth kept the drawn split (`to-` / `án`).
- **Decision:** the extractor joins line-break hyphens through the shared `text/linebreaks.py` (real hyphens kept). Set A truth now holds the joined word, taken from the known `corpus.HYPHEN_PAIRS`, not from the extractor's rule, so the oracle stays independent; drawn pages are unchanged and the four golden `line_break` phrases are built from the same pairs. Only SCANNED pages give `needs_ocr=True, text=None`; MIXED pages return their text layer. Invisible (OCR) text is included. PDFs open by path via `pdf_classify.open_pdf` (read-only), a zero-page PDF yields nothing and is not corrupt.
- **Consequences:** the testkit truth changed in this one place only; M0 accuracy baselines still hold (check green).

## D-028 · Change detector contract (M2-T07)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** `scanning/changes.py` takes `FileIndex` / `RemovedIndex` protocols (scanning may not import index) and writes nothing. `Moved(from_record=None)` means the text comes from a `removed_files` row of the last 30 days; M2-T08 reuses text for both kinds of move. Walker and hash errors pass through the stream as `WalkError`, not as change events, so the caller records the failure. An offline row whose size and mtime match again gives `Touched` (no hashing) so T08 can bring it online. `Deleted` only when stat of the stored path raises not-found; the root is re-checked after the walk, so a root lost mid-run deletes nothing. Memory is bounded by the missing-path candidates of one root.
- **Consequences:** the "result opened after file vanished" row is UI (M2-T11); crash safety is M2-T08.

## D-029 · Indexing pass 1 behaviour (M2-T08)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** one `UnitOfWork` per file event; a crash leaves no half-indexed file and the `runs` row unfinished. A file that changes while being read is recorded as `CHANGED_WHILE_READING` and retried next run. Deleted files keep their pages (compressed) in `removed_files` for 30 days; only complete or offline files are kept this way, so "moved out and back" reuse depends on that. A failed file is not retried while its size and mtime stay the same; `index --retry-failed` (or an extractor-set change) will re-queue failures when needed (revisit in M4 when `.doc`/`.docx` extractors arrive). Scanned PDFs get state `ocr_pending` and no pages until M3. `index/db.py` exports `IndexConnection` so services never import `sqlite3`.
- **Consequences:** M3 builds the OCR queue on `ocr_pending`; M2-T14 measures time and memory.

## D-030 · Query syntax and FTS building (M2-T09)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** terms are joined with explicit `AND` (FTS5 rejects a parenthesised OR group after an implicit AND); NUL is replaced by a space; every token is quoted so hostile input cannot raise a syntax error. A single word is searched as `("word" OR "finance token")`; phrases are not expanded; exact mode has no expansion (no `extra_tokens` in `pages_exact`). Year and date filters apply to the file's modified time (`files.mtime_ns`) as inclusive calendar dates; M2-T10 converts them to local midnight. Fuzzy mode raises `QueryError` until M3 (`pages_tri`). Optional inline filters `type:`, `folder:`, `year:`, `date:` are accepted as an advanced shortcut for the same filters the CLI/GUI pass; an unknown `key:` word is plain text, and a plain search needs no syntax (requirements unchanged).
- **Consequences:** M2-T10 runs `SELECT rowid FROM <table> WHERE <table> MATCH ?` from `MatchPlan`.

## D-031 · Search engine layering and result shape (M2-T10)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** the import contract makes `index` and `search` independent, so all search SQL lives in `index/search_queries.py` (`SqlMatchStore`) behind the `MatchStore` protocol that `search/engine.py` uses; architecture §1 updated (the earlier "search → index" exception is removed). Results count matching pages (one hit per page); BM25 weights `text_search` 1.0 and `extra_tokens` 2.0, score = -bm25; snippets are 160 characters cut at whitespace without ellipses (the CLI adds them); max page size 100; the default connection creates and migrates the index like indexing does. The "searched N files, N pages" line in the requirements example is added by the CLI (M2-T11) from index counts.
- **Consequences:** M2-T11 formats output; the slow test asserts search under 0.2 s on 100k pages.

## D-032 · CLI exit codes and results cache (M2-T11)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** exit codes are `ExitCode` (0 ok, 1 failure, 2 usage, 3 config, 4 all roots offline). `index` exits 0 when some files fail and shows the failed count (failures are data, listed by the future `status` command). `open N --folder` selects the file in Explorer. The results cache is `last_results.json` in the data folder (version 1, paths and pages only, never snippets, atomic write, replaced by every search). "Searched" counts are files not in state failed and all page rows. "More: --page N" appears only when a next page exists. `open` uses SumatraPDF `-page N` for PDFs when found, else the default viewer. `docsearch-cli-command` skill text corrected.
- **Consequences:** `Container` exposes `opening`; tests inject a fake opener so no viewer ever starts in tests.

## D-033 · Locked files in change detection (M2-T12)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the scenario tests found that a refused open (`FileLockedError`, not an `OSError`) escaped `ChangeDetector._hash` and aborted the whole indexing run.
- **Decision:** the detector catches it and yields `WalkError(path, LOCKED)`, so only that file is recorded as failed and retried next run. A read refused by a Windows byte-range lock during hashing still surfaces as `PERMISSION_DENIED` (the sniff step maps it to `LOCKED`, M1-T09); both reasons are retried on the next run and neither stops a run. Mapping it to `LOCKED` in the hash step as well is left until a real report shows it matters.
- **Consequences:** regression test `test_refused_open_is_recorded_as_locked_and_the_run_goes_on`.

## D-034 · Golden list on text PDFs: finance gaps closed, name oracle made whole-word (M2-T13)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the generated list reached 89.8% recall on the real services. D-019 requires 100% on the generator's format variants. Ten queries missed: dates written out ("ngày 02 tháng 10 năm 2024"), contract codes labelled `HĐ`, and one name that the oracle expected on a page holding only a longer name ("Đặng Thị Ánh").
- **Decision:** `FinanceRules` gets `date_words` (day, month, year words; empty when a language has none) and the `vi` pack sets it; a written-out date gives the same `d…` token as `15/03/2024`. `vi` code labels gain `HĐ` and `HD`; a label may now be followed directly by a digit or `-`, but not by a letter. In the testkit, the person and `d_letter` specs match whole words only (money, date and code keep the digit boundary). The target stays 100%.
- **Consequences:** other phrase categories (accents, no_accents, case, phrase) still use substring matching and pass today; review them if a longer-word prefix ever causes a miss. The owner's real golden list is read from `$DOCSEARCH_REAL_DATA/golden.toml` (paths relative to that folder; text-PDF queries are those without the `ocr` tag whose expected files are all PDFs); reports go to `reports/real/`.

## D-035 · OCR accuracy corpus: set A without the diacritic coverage block (M3-T01)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the first OCR run on `clean_300` scans of set A gave a CER of 21%. The cause is the five "alphabet" lines (`corpus.COVERAGE_LINES`, isolated vowels with every tone mark) that every generated page carries: Tesseract cannot read isolated letters and those lines held about 85% of the errors, for both PyMuPDF OCR and Tesseract run directly. Without them the same pages scored a CER of 1.1% (accent-insensitive 0.6%) with `tessdata_fast` and 1.25% with `best`.
- **Decision:** the target stays (CER < 2% on `clean_300`). The block stays in the text-PDF corpus (it is what tests accent-insensitive search); OCR tests and benchmarks use `generate_set_a(..., coverage=False)`. The block was never meant to be a realistic OCR target.
- **Consequences:** `generate_set_a` gains `coverage: bool = True` (default output unchanged). Real accuracy on diacritic-heavy text is measured on the owner's set B (M3-T05).

## D-036 · PyMuPDF OCR engine misses the 2% CER target; direct Tesseract meets it (M3-T01)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** on 56 pages of set A (`clean_300`, no coverage block, D-035) direct Tesseract (`--psm 3`, `vie+eng`) scores a mean CER of 1.1% with both `tessdata_fast` and `best`. The PyMuPDF engine scores 2.2% (fast) and 2.0% (best): MuPDF's Tesseract wrapper merges words ("Cổphần"), also when text is rebuilt from word boxes. The rest of the error (uppercase tone marks, `đ`→`d`) is the same for both.
- **Decision:** M3-T01's "CER < 2%" is not met by the PyMuPDF engine and is not weakened silently: its test uses a regression limit of 3.5% (observed 2.0–2.7%), and the 2% target moves to the engine that becomes the default. Direct Tesseract (M3-T02) must meet 2% in its tests; M3-T05 chooses the default engine by measurement (expected: direct Tesseract, which also gives real word confidence); the M3 gate requires CER < 2% on the default engine.
- **Consequences:** M3-T02 is not just a fallback and needs real-OCR tests at < 2%; the PyMuPDF engine stays as an alternative and for searchable-copy generation.

## D-037 · Tesseract output is requested with `-c` settings, not config names (M3-T02)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the `tsv` and `pdf` config names need a `configs/` folder next to the language data. The developer `tessdata_fast`/`best` folders (and a user-chosen `--tessdata-dir`) have none, so Tesseract printed `read_params_file: Can't open tsv` and silently returned plain text.
- **Decision:** `TesseractEngine` passes `-c tessedit_create_tsv=1` (TSV on stdout) and `-c tessedit_create_pdf=1` (searchable page, second pass, written to a temp `out.pdf`). `--psm` is always passed (default 3). With no `tessdata_dir` setting `TESSDATA_PREFIX` is required, otherwise `OcrUnavailableError`.
- **Consequences:** works with a bare tessdata folder; the installer only needs the `*.traineddata` files. Measured on 8 clean scans: CER 1.31% (psm 3 and 6 identical), mean word confidence 93.9.

## D-038 · Preprocessing works on PIL images; numpy and Pillow are runtime dependencies (M3-T03)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** architecture §3 sketched `PreprocessStep.apply(Pixmap)`. A PyMuPDF `Pixmap` would tie preprocessing to PyMuPDF and make steps hard to test.
- **Decision:** `PreprocessStep.apply(image: PIL.Image) -> PIL.Image`. Steps: `deskew` (projection-profile search in ±5°, skipped under 0.2°), `normalize` (percentile contrast stretch), `denoise` (3×3 median), `autorotate` (Tesseract OSD; "Rotate: N" is the clockwise correction; a near-blank page gives no answer and the page is left alone). numpy and Pillow move from dev to runtime dependencies; no OpenCV or scikit-image (installer size on an 8 GB PC).
- **Consequences:** engines render to a PIL image, run the pipeline, then OCR. `ocr/preprocess.py` is a little over 300 lines; split it if it grows. A 400-DPI A3 page is deskewed in about 0.6 s.

## D-039 · OCR job queue: lease fencing and automatic recovery (M3-T06)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** `attempts` is the fencing token: `heartbeat`, `complete` and `fail` only apply while the stored attempts still equal the claimed job's, otherwise they raise `LeaseLostError`, so a slow or stale worker cannot overwrite a job that was re-claimed. `claim()` first recovers expired leases in its own transaction (a crashed worker's job is claimable without a separate call); `recover_expired()` stays public. The queue takes an injected `Clock` protocol (`SystemClock` by default). `OcrJob` has `file_id, page, attempts, priority`; the worker name is stored but not returned. Errors are stored as codes (`lease-expired`, `timeout`), never document text.
- **Consequences:** workers (M3-T07) must treat `LeaseLostError` as "drop this result and take the next job". Migration 0002 is `ocr_jobs`; the next free migration is 0003.

## D-040 · OCR worker pool: result hand-off and process model (M3-T07)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** workers are `spawn` processes started from a picklable `WorkerSpec`; engines are resolved in the worker from a `module:function` string (default `docsearch.ocr:builtin_engines`). A worker does not write `pages`: it puts `(file, page, text, confidence)` on a result queue and then completes the job. The parent reads results with `poll_results()`, which also enforces page timeouts (kill, `fail(job, "timeout")`, replacement) and replaces dead workers; a slot stops being refilled after 3 crashes in a row. Pause and resume use a `control` table (migration 0003) and a worker re-reads it before each claim, so no new claim starts after a pause is visible. Workers lower their own priority (`platform/priority.py`, below normal).
- **Consequences:** a result may be lost (worker killed between `complete()` and the queue flush) or duplicated (`LeaseLostError` after queuing). The pass-2 consumer (M3-T08) must write pages as an upsert per (file, page) and reconcile jobs that are `done` but have no stored page by re-queuing them. Callers must keep polling.

## D-041 · Pass 2: when a file's OCR jobs are dropped, and the tessdata folder (M3-T08)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** (1) A changed, moved-out, deleted or offline-waiting file drops **all** its OCR jobs (`discard_file`, any state), because a `done` job of an old version would otherwise look like a lost result. (2) A scanned file stays `ocr_pending` when its root goes offline (only `complete` files become `offline`); pass 2 skips it silently (no jobs, no failure row) until the file is reachable, then OCRs it - without this, such a file came back as `complete` and its scanned pages were never read. (3) Lost results are reconciled (a `done` job with no stored OCR page is re-queued while attempts remain, then fails with `result-lost`); duplicates are an upsert. (4) The pool gets `dpi` from `Settings.ocr_dpi` and the language string from the enabled packs. (5) The tessdata folder still comes only from `TESSDATA_PREFIX`; `Settings.tessdata_model` ("fast"/"best") is not wired yet.
- **Consequences:** M3-T05 chooses fast vs best by measurement; wiring `tessdata_model` to a folder (bundled `tessdata` next to the app) is done with the installer in M6 (M6 packaging tasks must include it). Known and accepted: moving a file that is still `ocr_pending` re-queues its scanned pages; `ocr_files` does not compare the file stamp with the indexed one.

## D-042 · Searchable copies: location, back-fill and cost (M3-T09)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** copies live at `<app data>/copies/<hash[:2]>/<hash>.pdf` (named by content hash only; staging of OCR'd page PDFs in `copies/staging/<file id>/`, cleared by `prune_orphans()` after pass 1). Modes: `index-only` (default, D-002 still awaits the owner's confirmation) builds nothing; `index+copy` builds a copy when a file's OCR finishes; `on-demand` runs no OCR automatically and `CopyService.ensure_copy(file_id)` does it when asked. Text pages are copied unchanged, scanned pages use the OCR'd page; the copy is written to a temp name and renamed. A copy is dropped when its source is deleted or changed. A file that ends `failed` still gets a copy (failed pages keep the original page); a copy that cannot be built is logged by exception class only and does not change the file's state.
- **Consequences:** `index+copy` costs a second Tesseract pass per scanned page (`want_pdf_page`). There is no back-fill: switching to `index+copy` later builds copies only for files OCR'd afterwards, or when `ensure_copy` is called (the GUI "make searchable copy" action, M5). The source hash is not re-checked for a change during OCR.

## D-043 · Fuzzy search: trigram candidates, edit-distance verification (M3-T10)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the first version asked for half of a word's trigrams, which only forgives a one-letter OCR error in words of 8+ letters (and lets a 4-letter word match any page with a similar prefix).
- **Decision:** `pages_tri` (FTS5 trigram table on `text_search`, kept in sync by triggers, migration 0004) only produces **candidates**: for words of 4-7 letters the candidate trigrams include those of every one-letter substitution, deletion and insertion; 8+ letters use their own trigrams; at most 2,000 candidate pages per search, streamed. A candidate page counts when a page word is within 1 edit (4-7 letters) or 2 edits (8+ letters) of the query word (rapidfuzz Levenshtein). Words under 4 letters and phrases stay exact. Every query word must be satisfied, exactly or fuzzily, on the same page. Ranking: exact hits first, then fewer edits, then more shared trigrams, then page id; fuzzy-only hits have score 0. `FUZZY` also expands finance tokens like `NORMAL`.
- **Consequences:** on the synthetic scan set (one wrong letter in every word of 4+ letters) fuzzy recall is 88/88 where normal search finds 0; fuzzy search over 500 pages takes under 0.05 s. `pages_tri` adds 56% to the database on the synthetic 500-page set (40-word vocabulary; real text may cost more) - re-measure on real data at the gate. Known limit: a word of 8+ letters whose two typos leave none of its own trigrams is not a candidate; finance tokens cannot drive candidates.

## D-044 · Status, pause and resume semantics (M3-T11)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Decision:** `docsearch status` reports files by state, OCR pages (pending/running/done/failed), pages per minute and ETA, the last run and failures by reason (never paths or text); `--json` gives the same data; with no index it says so and exits 0. The OCR rate is the number of jobs completed in the last 5 minutes divided by 5 (needs `ocr_jobs.done_at`, migration 0005); ETA = remaining pages / rate, 0 when nothing remains, unknown when nothing finished in the window. `docsearch pause` / `resume` set the control row and are idempotent. **A pause survives an `index` run:** the pool never overwrites `paused`, and pass 2 does not start while paused - jobs stay pending, files stay `ocr_pending`, and `index` prints "OCR is paused - run docsearch resume".
- **Consequences:** schema version is 5. `Container` gains `status`. CLI tests live in `tests/unit/cli/`.

## D-045 · A refusal while hashing is a lock (M3-T12; supersedes the open point of D-033)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the set-C robustness test found that a file held with a Windows byte-range lock was recorded as `permission_denied` during indexing but as `locked` by `survey`. The lock is only enforced on read, which raises a plain `PermissionError` (errno 13, no `winerror`), indistinguishable from an access-denied error. A refused open is already turned into `FileLockedError` ("file is locked or access is denied") by `open_readonly`.
- **Decision:** in the change detector's hash step, a `PermissionError` becomes `WalkError(LOCKED)`, the same mapping `sniff` uses. `PERMISSION_DENIED` stays for denials found by the folder walk itself (listing/stat). Both are retried on the next run.
- **Consequences:** `tests/update/test_changes.py` and the scenario regression now expect `locked`; set C asserts it end to end.

## D-046 · Provisional OCR defaults from set A (M3-T05)
- **Date:** 2026-12-04 · **Status:** Accepted (provisional until the owner's set B is measured)
- **Context:** the full grid (DPI 200/300/400 × `fast`/`best` × preprocessing off/on × PyMuPDF/Tesseract) on 2 synthetic documents (6 pages) per profile, `docs/ocr-experiments.md`. Direct Tesseract beats PyMuPDF on every profile and DPI (1.1-2.1% against 2.4-3.7% CER). `best` is 1.2-1.7× slower and not clearly more accurate (at 300 DPI on clean scans it misses the 2% target: 2.07-2.13% against 1.4-1.5% for `fast`). Preprocessing adds 30-80% time and raises peak memory from about 140-230 MB to 230-490 MB, with no consistent accuracy gain. Differences under about 0.5 points are noise at 6 pages.
- **Decision:** default engine = direct Tesseract; tessdata model `fast` (`Settings.tessdata_model` default changes from `best` to `fast`); `ocr_dpi` stays 300; preprocessing is **off** by default (the steps remain available by configuration). `DEFAULT_SEC_PER_PAGE` for the survey estimate is 3.0 s (measured 1.6-3.7 s per page at 300 DPI, fast, preprocessing off, on this development PC). Poor scans (`poor_fax`) did best at 400 DPI with `best` (1.33%, 8.8 s/page): offer that as the setting for hard material, not as the default.
- **Consequences:** to be confirmed or changed when set B (real scans) is measured; M3-T14 must re-run the grid cells that matter on set B. `tessdata_model` is still not wired to a folder (D-041, M6).

## D-047 · Hard-material OCR setting (M3 gate, set A)
- **Date:** 2026-12-04 · **Status:** Accepted (provisional, with D-046)
- **Context:** end-to-end on 37 synthetic pages per profile with real OCR: the defaults (Tesseract, `fast`, 300 DPI) give fuzzy scan recall of 97-98% on clean, office and phone-photo scans but 94.6% on `poor_fax` (CER 1.86%, one page at 26%). The same pages with `best` data at 400 DPI give 96.8% (CER 1.03%).
- **Decision:** the defaults stay as in D-046. For poor scans the documented setting is `ocr_dpi = 400` with `tessdata_model = "best"` (about 2-3 times slower, higher memory). The GUI/CLI should offer it as a "hard-to-read scans" option (M5/M6).
- **Consequences:** the OCR memory test renders at 300 DPI; if 400 DPI becomes a default or a preset, re-run it (peak was 1,101-1,314 MB at 300 DPI with A3 input, budget 1,500 MB).

## D-048 · OCR defaults confirmed on set B (M3 gate)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the owner's set B: 67 readable documents (343 PDF pages, 51.0% scanned, 2 legacy-font files, no unreadable file) and 3 scanned pages with corrected text (small sample; stamps and tables inflate CER). Benchmark over the full grid: Tesseract CER 14-17%, PyMuPDF OCR 26-29%. The D-046 default (Tesseract, `fast`, 300 DPI) scores 15.9% at 2.8 s/page; the best cell (`best`, 300 DPI, preprocessing on) scores 14.1% at 5.2 s/page. Peak memory in the benchmark stays under 470 MB.
- **Decision:** D-046 and D-047 stand unchanged. The 2-point gain of the best cell does not justify about twice the time on a 3-page sample.
- **Consequences:** open gap: the real golden list was not run through OCR end to end (no harness for it; text-PDF queries pass 2/2). Set A covers scan recall (D-047). Re-measure with a larger set B (30+ queries, 10+ corrected pages) in M7. D-002 (default OCR mode) is still the owner's call.

## D-049 · Word unit definition and `.doc` conversion approach (M4)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** Word has no fixed pages, so a search hit needs another location; the plan said "unit = section, split very long sections (decision to log)". Real `.docx` samples (22 files, 33 units) have a longest unit of 3,965 characters.
- **Decision:** unit = body section (`sectPr`); a section over 4,000 characters is split at line boundaries into consecutive numbered parts (a line over 4,000 is cut at the last space). Headers and footers are added to the end of unit 1, footnotes and endnotes to the end of the last unit. Paragraph = one line, table row = one line (cells joined by tabs), text boxes read from `mc:Choice` only, tracked deletions and field codes ignored. A file with no text yields one empty unit. Text goes through NFC only. `.doc` is converted to a temporary `.docx` by Word (a PowerShell child process with timeout, read-only, macros disabled, no new dependency), with LibreOffice as the fallback; the DOCX extractor is reused.
- **Consequences:** search results for Word files show "section N" (a long section shows several parts). The rules are defined in `docs/plan/briefs/M4/M4-T01.md` and tested against an independent truth generator.

## D-050 · Legacy font conversion (VNI, TCVN3) rules (M4-T04)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** the survey flagged 2 real PDFs by font name (`VNI-Times`). Checked after the conversion was built (aggregates only): both already hold correct Unicode Vietnamese letters (about 220 letters beyond Latin-1 each), so they need no conversion; converting them would corrupt them.
- **Decision:** text is converted only when it is detected as legacy and holds no genuine Vietnamese letters (no letter beyond Latin-1 that is Vietnamese, and no combining mark); the encoding comes from the font name (`VNI-*` is VNI, `.Vn*` and TCVN3 families are TCVN3) and, without a font name, only from tone-heavy text. Word: per run when the run's font is legacy. PDF: per page from the page's font names. Tables: VNI 132 and TCVN3 134 entries; `Ỵ` and `ỵ` are left out in VNI because the two sources found disagree. Checked against well-known strings (`Hôïp ñoàng`, `Hîp ®ång`, `ViÖt Nam`, `QuyÕt ®Þnh` and others) as well as the implementer's independent fixtures.
- **Consequences:** plain legacy prose with few marker letters and no font name is not detected; a page that mixes real Unicode Vietnamese with legacy text stays unconverted; headers, footers and notes are converted run by run but do not set `legacy_font`. The conversion path has not met a real garbled file yet; re-check when the owner's set has one.

## D-051 · Indexer daemon and GUI process split (M5-T01)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** The desktop app must stay responsive while indexing and OCR run, and the plan allows no sockets.
- **Decision:** the GUI starts `python -m docsearch index --daemon` as a separate process. They share only `index.db`. Control keys in the `control` table: `daemon` (`run`/`stop`/`stopped`), `daemon_activity`, `daemon_heartbeat` (written every second by a thread, so a long pass is not shown as dead; older than 15 s counts as stopped), `daemon_error` (exception class name only). View models are plain Python with a shared `Observable` (`common/`); `QTimer` polls once per second. SQLite `busy_timeout` is now set before `journal_mode = WAL` so two processes opening a fresh index do not fail.
- **Consequences:** the daemon's second OCR step is redundant (`IndexingService.run` already runs pass 2); clean up later. The launch command must be revisited for the PyInstaller build in M6.

## D-052 · Search hit carries the file's OCR state; filter mapping shared by CLI and GUI (M5-T03)
- **Date:** 2026-12-04 · **Status:** Accepted
- **Context:** The window must mark files that are "Not fully read yet", and the CLI and GUI must build filters identically.
- **Decision:** the search SQL also reads `files.state`; `SearchHit.needs_ocr` is true for `ocr_pending` files (no extra query per row; CLI JSON unchanged). The CLI filter mapping moved to `services/search.py` (`build_filters`, `FILE_TYPES`); both interfaces call it. The result list knows its total up front and loads pages of 100 when a row is painted (no `fetchMore` growth), so the scrollbar is exact.
- **Consequences:** the old `ShellWindow` is no longer shown; remove it in a later task.

## D-053 · Scanned-page highlights: OCR on demand, no stored boxes (M5-T04)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** The preview must highlight words on scanned pages. Storing word boxes for every OCR page would bloat the index (about 48,000 pages).
- **Decision:** boxes are not stored. When a scanned page is previewed, the configured engine reads that one page through a new `WordBoxEngine.ocr_words` protocol (`OcrEngine` itself is unchanged); results are cached in an LRU of the last 20 pages, keyed by file, mtime, size, page and OCR settings. Highlights are fractions of the page so they scale with zoom. Text pages use the PDF word rectangles; PyMuPDF rectangles are mapped through the page rotation matrix. Word files show a text preview with highlighted spans.
- **Consequences:** previewing a scanned page costs one OCR call (a second or two); nothing is added to the index. Not covered by tests: F3 shortcuts, Ctrl+wheel zoom, PyMuPDF OCR on rotated scans.

## D-054 · FilterSpec and SearchMode live in domain (M5-T06)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** A saved search must hold its filters, `SavedSearch` is a domain object, and `domain` cannot import `search` (and `index`, a leaf, cannot either).
- **Decision:** `FilterSpec` and `SearchMode` moved to `domain/search_spec.py`; `search/query.py` re-exports them so existing imports keep working. Saved and recent searches are stored in table `saved_searches` (migration 0006: query definition only, never results); filters are stored as canonical JSON by `index/codec.py`. Recent searches keep the newest 20; only saved searches can be renamed; query text is never logged.
- **Consequences:** schema version is now 6.

## D-055 · Synthetic GUI screenshots allowed in docs/img/gui (M5-T07)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** The plan requires screenshots of the status bar, activity window and problem list in the docs. The repo hygiene test rejects `.png` files.
- **Decision:** allow `docs/img/gui/*.png` through the allowlist (`office-binary:docs/img/gui/*.png`). The only way to produce them is `scripts/make_gui_screenshots.py`, which renders the widgets offscreen from fake services with fictional file names. Screenshots of real documents or real data stay forbidden (D-008); the large-file rule still applies (under 1 MB each).
- **Consequences:** regenerate the images with the script when the look changes.

## D-056 · Closing the app keeps the indexer running (M5-T09)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** The tray icon lets the app live in the background; the indexer is a separate process that keeps the index fresh.
- **Decision:** closing the window hides it to the tray; "Quit" ends the window but leaves the indexer running; "Quit and stop indexing" stops it first. Without a tray, closing the window also leaves the indexer running. Notifications are sent only when a run finishes (once per run, keyed by its start time) and the first time a problem appears (re-armed after the problem list is opened); never for routine progress; they can be turned off. The tray is a hot key (Ctrl+Alt+F, `RegisterHotKey`) plus icon; if the key is taken the app says so once and goes on.
- **Consequences:** a user who wants to free the CPU must choose "Quit and stop indexing" or Pause. Real tray balloons were not exercised on a real taskbar; check at the gate.

## D-057 · Index at rest: no application encryption in 1.0; use BitLocker (M6-T07)
- **Date:** 2026-12-05 · **Status:** Accepted (owner may revisit after IT confirms the Windows edition of the finance PCs)
- **Context:** the requirements ask for the data to be protected on the PC. Options measured with `scripts/bench_encryption.py` on a synthetic index (2,000 one-page generated files, 2.76 MB): A plain file in the user profile (default); B whole-file DPAPI (index sealed in 1 MiB chunks at stop, unsealed to a plaintext working copy at start); C Windows disk encryption (BitLocker, or EFS where available), no code.
- **Numbers:** search p50/p95 A 2.30/2.41 ms, B 2.17/2.35 ms (B searches the plaintext copy, so no per-query cost); size ratio B/A 1.0003; start overhead A 1.3 ms, B 187 ms; stop overhead A 0, B 191 ms; DPAPI cost 0.067 s per MiB protect, 0.065 s per MiB unprotect (blob overhead 230 B per chunk). Estimate, not measured: a real index several times larger adds several seconds at each start and stop.
- **Decision:** keep option A as the default and document BitLocker (or EFS where the Windows edition allows it) in the install guide. Do not build whole-file DPAPI for 1.0. `platform/dpapi.py` (protect/unprotect, current-user scope) stays as a tested helper for a later M7 item.
- **Why:** speed is not the problem; structure is. B leaves a plaintext copy while the app runs and after a crash, needs one owner for that copy while the GUI and `index --daemon` share the index (D-051), loses saved searches if the Windows account is lost, and does not protect against programs running under the same user. Disk encryption covers all files, the index included, with no code.
- **Consequences:** the install guide (M6-T10/T11) must say how to check that BitLocker or device encryption is on. Re-measure on the owner's real index before any M7 work on B.

## D-058 · Packaged build layout: two programs, bundled Tesseract, sockets in the bundle (M6-T09)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** PyInstaller one-folder build (`scripts/build.ps1`, `build/docsearch.spec`) of the GUI and the command line.
- **Decision:** the GUI is `DocSearch.exe` and the command line is `docsearch-cli.exe` (Windows file names ignore case, so `docsearch.exe` would overwrite the GUI program). A frozen build starts the indexer and the nightly task with the CLI program, never the GUI one (`common/paths.cli_program`). The build bundles `tesseract.exe` with only the DLLs it needs and the `vie`/`eng`/`osd` data of the configured model (`Settings.tessdata_model`, default `fast`) under `docsearch/tessdata/<model>`; `TESSDATA_PREFIX` still overrides (D-041). The testkit, tests and QtWebEngine/QtNetwork are excluded. `_socket.pyd` is in the bundle because the standard `multiprocessing` needs it for the OCR and indexer workers; application code imports no network module (the network-ban test still passes) and the installer's outbound-block firewall rule (M6-T10) covers the programs. No fonts are bundled (none exist in the repo). The build is 470 MB.
- **Consequences:** installer and docs refer to `docsearch-cli.exe`. The Tesseract and tessdata licences (Apache-2.0), PySide6 (LGPL-3.0) and PyMuPDF (AGPL-3.0) texts ship in `licenses/` with `THIRD_PARTY_NOTICES.md`; the repository link is not written into the notices file (add it from the front page or with `gen_notices.py --repo-url`).

## D-059 · Excel workbooks are indexed by default; unit = visible sheet (M7-T01)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** M7 proves the plugin design with `.xlsx`. The gate is that no file in `services/`, `index/` or `search/` changes.
- **Decision:** `XlsxExtractor` reads visible sheets only, one unit per sheet (a sheet over 4,000 characters is split at row boundaries with the same helper as Word), non-empty cells joined by tabs, the sheet title as the first line. Cached formula results are read (`data_only`); a formula without a cached value is skipped. Dates are written `DD/MM/YYYY` (plus `HH:MM` when not midnight), whole numbers without `.0`, error cells skipped. One sheet is read up to 200,000 non-empty cells (warning with reason code `sheet_truncated`). `*.xlsx` is added to the default `include_globs`, so existing installs with a saved config keep their own list until they add it.
- **Consequences:** a text cell that is exactly an error literal such as `#N/A` is skipped too. Password-protected workbooks are already classed `FAKE_EXTENSION` by sniffing. The gate check held: the diff of `services/`, `index/`, `search/` is empty.

## D-060 · Extra languages leave M7 and wait in the backlog (M7 gate)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** M7-T03 (an additional document or UI language) was planned "when requested". No language has been requested, and an open task blocks the milestone push checks.
- **Decision:** remove M7-T03 from the M7 task list and keep the work in the M7 format backlog. When the owner asks for a language, add a task with the next free ID and a full brief. The M7 gate (xlsx plugin, core untouched) is unchanged and passed.
- **Consequences:** the task ID M7-T03 is not reused.

## D-061 · Multi-word terms are highlighted as one sequence (search snippets)
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** a code such as `AB.01.XY123.09` is one search term, and the index already matches it as a phrase. The snippet code split every term into words and marked each word wherever it stood on the page, so a search for one document number marked every `01` and `09`, and centred the snippet on the first of them.
- **Decision:** `text/snippet.split_terms` gives single words and word sequences. A term of one word is marked wherever it appears; a term of several words (a quoted phrase or a code with separators) is marked only where all its words follow each other, as one span. `find_spans` and `build_snippet` take the sequences as an optional argument.
- **Consequences:** matching is unchanged (separators are still ignored, so the same words with spaces also match). The preview (`services/preview.py`) follows the same rule for text units and for page images: the query text is split into pieces at spaces, text in double quotes is one phrase, and a run of word boxes is marked only when its words equal the sequence (even across boxes).

## D-062 · The desktop app searches on Enter, not while typing
- **Date:** 2026-12-05 · **Status:** Accepted (owner request; replaces the "results as you type" part of M5-T03)
- **Context:** a document number such as a contract code is typed in pieces. The 250 ms search while typing ran on every pause and showed results for half a code.
- **Decision:** typing only updates the query text. Enter in the search box starts the search. Changing a filter, the match mode or the spelling-tolerance checkbox still re-runs the current query at once. `DEBOUNCE_MS` and its timer are removed.
- **Consequences:** the command line and the window still give identical results. `requirements/DocSearch.md` and the README say "when Enter is pressed".

## D-063 · Explorer is started with a ready command line (show in folder)
- **Date:** 2026-12-05 · **Status:** Accepted (bug fix; corrects the quoting rule in the M5-T05 brief)
- **Context:** "Show in folder" passed `["explorer", "/select,<path>"]` and the searchable-copy reveal passed `["explorer", '/select,"<path>"']` to `subprocess`. `list2cmdline` wraps the argument in quotes when it has a space and escapes inner quotes as `\"`. Explorer reads its own command line, not by C runtime rules, so it opened Documents (checked on Windows 11: a space or a comma broke the first form; the second form never worked).
- **Decision:** `platform/opener.explorer_select_command(path)` builds `explorer /select,"<absolute path>"` and `WindowsOpener` starts it as one string through an injected `start_command` (`subprocess.Popen(str)`, passed to Windows unchanged, no shell). `show_in_folder` and `reveal` share it. `CopyService.ensure_copy` raises `CopyError` when the copy file is missing after pass 2, because pass 2 only logs a failed assembly.
- **Consequences:** a Windows path cannot contain `"`, so quoting the path is enough. Unit tests check the command string only; no Explorer window is opened by the test suite.

## D-064 · A UI refresh milestone (M8) comes before finance data; later milestones move up by one
- **Date:** 2026-12-05 · **Status:** Accepted (owner request)
- **Context:** the owner asked for the desktop app to be restyled after a dashboard-style reference screenshot (white top bar with tabs, light grey page, gradient number tiles, white cards with charts). Plan IDs must be `M<number>` (commit tooling), and M8–M16 were reserved for the feature roadmap, none started.
- **Decision:** the UI refresh is milestone M8 (`docs/plan/M8-ui-refresh.md`), run with `docsearch-phase`. The roadmap milestones move up by one: finance data M9, finance checks M10, meaning-based search M11, local assistant M12, cloud AI M13, MCP server M14, finance agent M15, teams M16, plugin ecosystem M17. Scope chosen by the owner: the new look for every screen plus an Overview tab with number tiles and charts; search keeps all its features.
- **Consequences:** `docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md`, `CLAUDE.md` and the README use the new numbers. Older decisions and changelog entries keep the numbers they were written with (M8 there means finance data, now M9).

## D-065 · The new look is DocSearch's own theme module; charts are painted, not QtCharts
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** the reference screenshot belongs to another vendor's product. The style (layout, cards, soft gradients) is followed; its logo, name and exact branding are not.
- **Decision:** one `gui/theme/` module holds every colour, radius, spacing and font as frozen tokens and builds the Qt stylesheet; no colour literal is allowed elsewhere in `gui/` (test). Palette: page `#F4F6FA`, white cards with `#E4E8F0` border and 8 px radius, Segoe UI, accents purple / blue / green / orange gradients (see M8 design). Number tiles, donut and bar charts are small `QPainter` widgets; QtCharts is not used, so the installer does not grow.
- **Consequences:** restyling later means editing tokens only. Charts are simple (no zoom, no hover) by design.

## D-066 · Search results are grouped by file (CLI and desktop app, on by default)
- **Date:** 2026-12-05 · **Status:** Accepted (owner request)
- **Context:** results are one row per matching page, so a file that matches on pages 25 and 27 fills two rows and long files push other files down the list. The owner asked for the hits of one file to be shown together.
- **Decision:** a new `SearchService.search_files(...)` returns one `FileGroup` per matching file: file path, kind, `needs_ocr`, the number of matching units, the matching unit numbers in order, and the hits (snippets) of its best units, at most `MAX_HITS_PER_FILE` (20), shown in page order. Files are ranked by their best hit (exact tier before fuzzy tier, then BM25); paging and the total count are over files, and the result also carries the page-hit total. The existing per-page `search()` is unchanged; the accuracy harness and Excel export keep using it. Grouping is the default in both interfaces: the desktop app shows an expandable file row ("2 matches · pages 25, 27"; arrow shows one sub-row per page; a sub-row opens the preview at that page) with a "Group by file" toggle; `docsearch search` prints one numbered entry per file with its pages under it, `--no-group` gives the old list, and `docsearch open N` opens file N at its best page. Built as M8-T11 (service + CLI) and M8-T12 (desktop list).
- **Consequences:** "Found N results" now counts files ("Found 9 files, 23 pages"). CLI and GUI stay identical because both group in the service (parity test extended). Grouping is done in SQL per file, so memory stays bounded by the page size, not by the number of hits.

## D-067 · Word files are previewed with their original layout, from a cached PDF made by Word
- **Date:** 2026-12-05 · **Status:** Accepted (owner request)
- **Context:** the preview shows a Word file (`.docx`, `.doc`) as plain text with highlighted spans (D-053, M5-T04), so fonts, tables, images and page layout are lost. The owner asked for the preview to look like the original file, with the matches highlighted, and the original never changed. Every staff PC has Microsoft Word.
- **Decision:** when a Word file (`.docx` or `.doc`; not `.xlsx`) is previewed, Microsoft Word makes a PDF rendering of it: the existing PowerShell child process (`WordConverter`, M4-T02), document opened read-only with macros disabled and no dialogs, saved with `SaveAs2(target, 17)` (PDF), 60 s timeout. The preview shows that PDF like any PDF page: real page image with the matched words highlighted from its text layer. No LibreOffice fallback and no setting: when Word fails (missing, password, timeout) the current text preview is shown with a short note. While Word works the pane shows "Preparing original layout…" (no text first).
  - **Cache with invalidation:** the PDF is kept in `preview-cache/<h[:2]>/<h>.pdf` under the data folder, `h` = SHA-256 of the normalized path (never the file name), with a sidecar `<h>.json` holding the source size and modified time. A cached copy is used only when both still match the file on disk; otherwise it is deleted and rebuilt. The indexer deletes the entry when it sees a file changed, moved or deleted. Total size is capped at 500 MB; the least recently viewed copies go first. Writes are atomic (temp file + rename), so the GUI and the indexer process can touch the folder at the same time.
  - **Pages:** results and next/previous match keep using index units (sections). A section is shown as the layout page that holds its first match: the n-th occurrence of the first matched word in the file's units is mapped to the n-th occurrence on the layout pages (first page when not found); the pane shows the layout page ("page 7 of 12").
  - Built as M8-T13 (Word PDF export + cache) and M8-T14 (preview service + GUI).
- **Consequences:** the first preview of a Word file takes a few seconds (Word start-up); later ones are instant until the file changes. A file changed without a new size or modified time keeps its old rendering (same rule as the indexer). Page breaks follow this PC's fonts and printer. The cache holds document content, so it stays in the protected data folder (same ACL as the index), never in the repo. The original file is only read.

## D-068 · The theme sets a light palette and one Qt style, whatever the Windows colour mode
- **Date:** 2026-12-05 · **Status:** Accepted
- **Context:** the first screenshot review (M8-T08 harness) showed dark areas on a PC in Windows dark mode: page backgrounds, the preview area, scroll-area insides and list frames take the system palette wherever the stylesheet sets no colour. Check boxes were barely visible and the Settings dialog opened at 328 px wide, cutting off its fields.
- **Decision:** `apply_theme` sets the `Fusion` style and a `QPalette` built from the tokens (window = page, base = card, text, button, highlight = selection, …), so every widget has a light colour even where QSS is silent; QSS adds check-box and radio indicators. Dialogs get a token-based minimum size. Fixes are task M8-T16; the screenshot harness is the check.
- **Consequences:** the app looks the same in Windows light and dark mode (a dark theme is a later, token-only change). Fusion replaces the native Windows style for controls; the look is defined by the theme.

## D-069 · Qt tests run only in the GUI step; a guard fails tests that leave background work
- **Date:** 2026-12-06 · **Status:** Accepted
- **Context:** the main pytest step failed now and then (`index.db` back after a delete, empty status output). Root cause (M8-T17): Qt tests under `tests/gui/` without the `gui` marker ran in the main suite; work they queued on Qt's global thread pool ran later and called `open_default_index()` in whichever test's data folder was active (about 2000 such opens per run).
- **Decision:** `tests/gui/conftest.py` marks every test in `tests/gui/` as `gui`. An autouse fixture in `tests/conftest.py` waits up to 2 s after each test for threads, child processes and the Qt global pool it started, then fails the test naming what is left. The allow-list of long-lived threads is empty.
- **Consequences:** a leaking test fails at once and names the culprit instead of breaking a later, unrelated test. Running a `tests/gui` file directly still works; `-m "not gui"` no longer picks up Qt tests.


## D-070 · The user guide opens in a Help window inside the app
- **Date:** 2026-12-06 · **Status:** Accepted
- **Context:** the M8-T15 brief had the Help (?) button open `user-guide.vi.md` / `user-guide.md` in the default viewer, like a result file. Office PCs usually have no program for `.md`, so staff would get Windows' "How do you want to open this file?" prompt or raw Markdown in Notepad, without the pictures.
- **Decision:** the guides stay Markdown (one source, readable on GitHub). The Help button opens a small window in the app (`QTextBrowser` with `setMarkdown`, search path = the guide folder so the pictures load), in the UI language. A missing guide shows the usual "moved or deleted" message. Nothing is opened outside the app.
- **Consequences:** works offline on every PC with no extra program. Qt's Markdown support covers headings, lists, bold, tables and images, which is all the guide uses; keep the guide to that subset.

## D-071 · A query word is expanded with finance tokens only when it is wholly a finance value
- **Date:** 2026-12-06 · **Status:** Accepted
- **Context:** the owner searched for a contract number of the form `HĐ.<nn>.<letters+digits>.<nn>.<nnnnnn>` and got pages that do not contain it. The query parser added every finance token found *inside* a word as an OR alternative (D-025, M2-T09). `HĐ` is a code label, so `HĐ.01…` gave the code token `01`, and the search became `"hd.01…" OR "01"`, which matched every page with "01" and highlighted that "01". The same happened to words like `ABC.2024` and `PO-2024-17` (`OR amt2024`).
- **Decision:** `FinanceTokenizer.word_tokens(word)` returns the tokens only when the dates, codes and amounts found cover the whole word (only punctuation left). The query parser uses it; `15/03/2024`, `1.500.000`, `2024` and `MST:0123456789` expand as before. Index-time tokens (`tokens` / `extra_tokens`) are unchanged, so no re-index is needed.
- **Consequences:** an identifier that contains a number is searched only as itself. A user who wants the number alone types it as its own word.

## D-072 · The installer offers to install SumatraPDF from a bundled copy; later milestones move up by one
- **Date:** 2026-12-07 · **Status:** Accepted (owner request); amended by D-074
- **Context:** the owner asked that the installer ask the user, with an approve button, to install anything the app needs that is missing on the target PC. A check of the built bundle showed the app itself needs nothing from the PC: Python, Qt, the Visual C++ runtime DLLs (`MSVCP140*`, `VCRUNTIME140*`), Tesseract and the language data are all inside `dist\DocSearch`. The only optional extra is SumatraPDF, which opens a PDF at the matching page (requirements, "Open at page"); without it the default viewer opens page 1. The app looks for SumatraPDF on PATH and in Program Files only, but SumatraPDF's own installer installs per user into `%LOCALAPPDATA%\SumatraPDF` by default. Windows 10/11 64-bit is required and cannot be installed by a setup program. Plan IDs must be `M<number>` (commit tooling) and M9–M17 were reserved for the feature roadmap, none started.
- **Decision:** `DocSearch-Setup.exe` carries SumatraPDF's 64-bit installer (the file is a build input, like Tesseract; nothing is downloaded at install time – offline rule). When SumatraPDF is not found, a wizard page explains what it adds and asks for approval; on approval the installer runs the bundled copy silently for the current user (no administrator rights) and, when no SumatraPDF settings file exists yet, writes one with its update check turned off (requirements, privacy). Declining or a failed install never fails the DocSearch install; the final page says so. The installer stops with a clear message on Windows older than 10 (it already refuses 32-bit). The app also finds SumatraPDF in `%LOCALAPPDATA%\SumatraPDF`. SumatraPDF's licence (GPL-3.0) is added to the licence files and notices. The work is milestone M9 (`docs/plan/M9-installer-prereqs.md`); the roadmap milestones move up by one: finance data M10, finance checks M11, meaning-based search M12, local assistant M13, cloud AI M14, MCP server M15, finance agent M16, teams M17, plugin ecosystem M18. Rejected: downloading SumatraPDF at install time (breaks the offline rule, fails without internet); only telling the user where to get it (the owner wants the installer to do it).
- **Consequences:** `build/installer.iss`, `scripts/build.ps1`, `scripts/installer.ps1`, `build/build_config.py`, `scripts/gen_notices.py`, `src/docsearch/platform/opener.py` and their tests change in M9. The setup file grows by about 10 MB. `docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md` and `CLAUDE.md` use the new numbers; older decisions and changelog entries keep the numbers they were written with (M9 there means finance data, now M10).

## D-073 · On request, archives (.zip, .7z, .rar) are extracted into a new folder next to them
- **Date:** 2026-12-07 · **Status:** Accepted (owner request)
- **Context:** the owner asked for a function that finds every compressed file in the indexed folders and extracts it in its own folder, so the documents inside become searchable. Archives are not indexed today (unknown extension). The requirements say originals are never modified and anything DocSearch makes goes into its own cache folder, never into the user's folders. Asked to choose, the owner picked: extract next to the archive (not into the cache), formats ZIP + 7z + RAR, built as plan tasks with a CLI command and a GUI action.
- **Decision:**
  - **What runs:** `ArchiveService` finds archives under the configured roots (by magic bytes; a `.docx`/`.xlsx` is never treated as an archive) and extracts each one into a **new** folder next to it named after the archive (`Contracts.zip` → `Contracts\`). It runs only when the user starts it (`docsearch extract-archives`, a GUI action with a confirmation that shows how many archives, their total size and where the files go); never from the watcher, the nightly task or an index run. `--dry-run` lists what would happen and writes nothing. The next index run picks up the new files like any others.
  - **Never overwrite, never modify:** the archive itself is only read, never changed, moved or deleted. When the target folder already exists the archive is skipped (`target_exists`) unless DocSearch made that folder. Each archive is extracted into a hidden temporary folder beside the target (same drive) and renamed to the target only when complete; a leftover temporary folder from a crash is removed on the next run. Only files DocSearch creates are ever written.
  - **Remembered in the database, not in user folders:** a new table `archive_extractions` (archive path, size, mtime, BLAKE2 hash, target folder, state, reason, time) records what was extracted, so an unchanged archive is not extracted again and no marker file is written. An archive that changed is reported, not re-extracted over the old folder.
  - **Safety:** member paths that are absolute, contain `..` or a drive letter, or are links are refused (whole archive fails, `archive_unsafe_path`). Limits (settings, defaults): 20,000 members, 4 GB uncompressed per archive, compression ratio 200:1 (zip bombs), and free disk space of uncompressed size + 10 %. Nested archives are extracted in the same run up to depth 3. Encrypted archives fail with `archive_encrypted` (no password prompt); damaged ones with `archive_corrupt`; 7z/RAR without the extractor with `archive_tool_missing`. New `FailureReason` codes are added, never renamed (enum rule).
  - **Formats:** `.zip` with Python's `zipfile` (stdlib; legacy non-UTF-8 member names decoded as cp437, then retried as cp1258/cp1252 when the result looks wrong). `.7z` and `.rar` with the **7-Zip console** (`7z.exe` + `7z.dll`, 64-bit) bundled inside the app like Tesseract – a build input, nothing downloaded, run as a child process with a timeout, list first (`l -slt`) so the safety checks run before anything is written. 7-Zip is LGPL-2.1 with the unRAR restriction (extraction only); its licence goes into the notices. Rejected: `py7zr` + `rarfile` (two libraries and `rarfile` still needs an external unrar), relying on a 7-Zip or WinRAR already on the PC (often missing on office PCs).
  - **Layers:** a new infrastructure package `archives/` (`ArchiveReader` protocol + registry: `zip_reader.py`, `sevenzip_reader.py`; `safety.py`; `writer.py`), so a new format is a plugin. `services/archives.py` orchestrates; `cli/commands/extract_archives.py` and the GUI call only the service. Logs carry paths and reason codes only.
  - **Plan:** tasks M9-T06…M9-T11 in milestone M9 (renamed "Installer prerequisites and archive extraction") because the 7-Zip files are a new bundle input next to SumatraPDF; the M9 gate covers both. Rejected: a new milestone (would renumber the roadmap again one day after D-072).
- **Consequences:** requirements: new "Archives" rule beside "Originals" – DocSearch now writes into user folders, but only new folders, only on request. `docs/architecture.md` (package map, §4 schema, §7 extension point), `docs/plan/M9-installer-prereqs.md`, `docs/plan/README.md` (milestone row, owner input: 7-Zip console files), `docs/roadmap.md` and `README.md` change now; code in M9-T06…T11. Pyproject import-linter layers gain `docsearch.archives`. The setup grows by about 2 MB.

## D-074 · SumatraPDF is offered only when the PC has no PDF program; PDFs open at their page in the user's own program
- **Date:** 2026-12-07 · **Status:** Accepted (owner request)
- **Context:** at the M9 gate the owner raised security: if the PC already has a PDF program, SumatraPDF must be left out. The bundled SumatraPDF 3.6.1 installer is genuine (valid signature of its author, hash equal to the winget record), but a copy installed by our setup has its update check turned off (offline rule), so it would never offer security fixes; browser PDF viewers (Chrome, Edge, Firefox) run sandboxed and update themselves. On Windows 11, Chrome or Edge is registered for `.pdf` on almost every PC. The owner chose: any registered PDF program counts, browsers included.
- **Decision:** (1) The setup offers SumatraPDF only when SumatraPDF is not found **and** no program is registered for `.pdf` (the user's choice `HKCU\…\FileExts\.pdf\UserChoice` ProgId, the `HKCR\.pdf` default value, or any `HKCR\.pdf\OpenWithProgids` entry). Otherwise the page is skipped. Everything else of D-072 stays (bundled copy, approval, silent per-user install, update check off, Windows 10 check). (2) The app opens a PDF result in the user's default PDF program (from the Windows file association): SumatraPDF → `-page N`; Chrome, Edge, Firefox or Brave → the file URL with `#page=N`; any other program → the file opens (page 1). SumatraPDF found on disk but not the default is used only when no program is registered for `.pdf`. Rejected: removing SumatraPDF from the setup entirely (a PC without any PDF program would then open nothing); counting only dedicated PDF apps (would still install an un-updated viewer next to the browser).
- **Consequences:** new tasks M9-T12 (`build/installer.iss`, its tests, the install section of both user guides, README) and M9-T13 (`platform/file_assoc.py` new, `platform/opener.py`, tests, requirements "Open at page", user guide). The M9 gate checks: on a PC with Chrome/Edge as PDF program the SumatraPDF page does not appear, and a PDF result opens at its page in that browser. D-072 is amended by this decision for when the page appears and which viewer the app uses.

## D-075 · GitHub Actions builds the installer on milestone tags and on request; inputs are pinned by hash; later milestones move up by one
- **Date:** 2026-12-07 · **Status:** Accepted (owner request); amended by D-076 (draft releases)
- **Context:** after M9 the owner asked for a GitHub CI build of the installer, so it no longer depends on one PC. The build needs Python 3.12 with the exact packages, Tesseract 5.4.0.20240606 and the `eng`/`vie`/`osd` fast language data, 7-Zip 26.06, the SumatraPDF 3.6.1 installer and Inno Setup 6.7.3 – on the build PC these were placed by hand. `requirements-dev.lock` is stale (no PySide6, no PyInstaller). The repo is public; GitHub's Windows runners are free for public repos. Pushes happen only at milestone gates (D-010), so a workflow can first run on GitHub at the push that adds it.
- **Decision:** milestone **M10 · Installer build in GitHub CI**. A workflow `.github/workflows/installer.yml` runs on tags `M*-done` (pushed by `commit_tool.py push`) and on manual "Run workflow"; it builds the app and compiles `DocSearch-Setup.exe`, and keeps it with its SHA-256 as a **workflow artifact for 90 days** – no public release; the README keeps "no download yet" until staff have tried the installer. Every build input is listed in `build/build-inputs.json` with its official URL, version and SHA-256 and fetched by `scripts/fetch_build_inputs.ps1`, which refuses any file whose hash differs (the offline rule covers the app, not the build machine; `build.ps1` and `installer.ps1` stay offline). Actions are pinned to commit SHAs, the workflow token is read-only, no secrets are used. Python packages come from a refreshed `requirements-dev.lock` (the exact versions that built the M9 installer). The roadmap milestones move up by one: finance data M11, finance checks M12, meaning-based search M13, local assistant M14, cloud AI M15, MCP server M16, finance agent M17, teams M18, plugin ecosystem M19. The M10 gate is checked locally (the fetch script downloads every input into an empty folder and all hashes match; `build.ps1` + `installer.ps1` with those inputs print BUILD OK and INSTALLER OK; workflow tests pass); the first GitHub run starts with the `M10-done` push and is watched and reported – a failure becomes a fix task in the next push. Rejected: a public Release per tag (installer not yet tried by staff; publishing is the owner's call later); building on every push (pushes are milestone-only anyway); Python for the download script (keeps network code out of Python files entirely).
- **Consequences:** new files `.github/workflows/installer.yml`, `build/build-inputs.json`, `scripts/fetch_build_inputs.ps1`, their tests; `requirements-dev.lock`, `docs/dev-guide.md`, `README.md` change. `docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md` and `CLAUDE.md` use the new numbers; older decisions and changelog entries keep the numbers they were written with.

## D-076 · Milestone tags and ticked manual runs make a draft GitHub release; the owner publishes it
- **Date:** 2026-12-08 · **Status:** Accepted (owner request)
- **Context:** the first GitHub installer build passed (run on `042ff04`, artifact `DocSearch-Setup-main`, 142 MB). The owner wants the installer on the repository's Releases page. D-075 kept it as a 90-day workflow artifact only, with no public release, because staff have not yet tried the installer. Anything on the Releases page is public. The app is AGPL-3.0 because of PyMuPDF, and its source is the public repository itself.
- **Decision:** amends D-075.
  - A new job `release` in `.github/workflows/installer.yml` runs only after a passed `build` job, in two cases: for a milestone tag `M*-done`, or for a manual "Run workflow" with the new checkbox **Make a draft release** ticked (off by default). The release is created as a **draft** with `DocSearch-Setup.exe` and `installer.sha256.txt` attached.
  - A draft is seen only by people with write access. It becomes public when the owner presses **Publish** on GitHub, so the owner can test the installer first.
  - Naming: a tag run uses the tag itself (for example `M11-done`). A manual run uses `v<version>-build.<run number>`, for example `v0.1.0-build.4`, with the version taken from `pyproject.toml`. GitHub creates that tag on the built commit when the release is published.
  - The title is `DocSearch <version> (<ref>)`. The notes link to the run and the hash file, and say the installer has not yet been tried by real staff.
  - Only the release job gets `contents: write`. It runs on Linux, uses only the pinned `actions/download-artifact` v8.0.2 and the runner's `gh` CLI, and does not check out or run project code. Values reach its script only through `env`. The build job's token stays read-only, and there are still no secrets.
  - The 90-day artifact stays as before.
  - Rejected:
    - Publishing at once (the owner wants to review each installer first).
    - Releasing on milestone tags only (the owner wants to release the current `main` without waiting for M11).
    - A third-party release action (`gh` is preinstalled and maintained by GitHub).
- **Consequences:**
  - `installer.yml` and `tests/test_ci_workflow.py` change.
  - `docs/dev-guide.md`, `docs/roadmap.md`, `docs/plan/README.md` and `README.md` describe draft releases.
  - D-075's status becomes "amended by D-076".
  - M10 gets task M10-T06.

## D-077 · The desktop app, the CLI and the background indexer always write a diagnostic log, with resource metrics, kept 30/90/120 days
- **Date:** 2026-12-10 · **Status:** Accepted (owner request)
- **Context:** on a second PC the installed app indexed no files and showed no reason. Before this change the log file was written only when the CLI was started with `--verbose`. The desktop app never set up logging, and the background indexer it starts runs with no console and with its output thrown away. So nothing was recorded. A test with the packaged build found the cause: folders marked *system* (for example folders with a custom icon) are skipped, with everything inside them, and nothing says so. The owner asked for logs that a user can send. The logs must be detailed but light, be deleted after 30, 90 or 120 days, and record RAM and CPU use so performance can be improved later.
- **Decision:**
  - Every program run logs at INFO to the folder `%LOCALAPPDATA%\DocSearch\logs`, one file per day (`docsearch-YYYY-MM-DD.log`). `--verbose` only adds DEBUG lines. All three programs share the file, and each line carries the process id. The file is opened, appended and closed for each line, so no file stays open: processes never clash over a rename, and **Delete index** can remove the logs while the app runs.
  - Light: after 20 MB in one day, only warnings and errors are written that day. At each start, daily files older than the new setting `log_keep_days` are deleted (30, 90 or 120; default 90), along with the old single `docsearch.log*` files. The setting is in `config.toml` only for now.
  - At start: program, version, Python and Windows version, packaged or not, data folder, config file, file types, excluded folders and patterns, and each source folder with its state (`ok`, `missing`, `not a folder`, `marked hidden/system`).
  - While indexing: each folder checked with its number of changes, each hidden or system folder or file skipped, the run totals, and the file being processed when a run stops, with the traceback.
  - Errors: a CLI command error is logged with its traceback and cause. A failed indexer pass is logged with its traceback, where before only the error's class name was logged. Uncaught errors in the program or a thread are logged by hooks set by the two entry points. The app logs the command line it starts the indexer with, and the indexer's exit code when it ends with an error.
  - Resource metrics: `platform/resources.py` reads, through Win32 calls with no new dependency, the working set, peak working set, private bytes and CPU time of a process group, and the machine's memory load. `services/metrics.py` writes one line `metrics program=… event=… processes=… rss_mb=… peak_mb=… private_mb=… cpu_pct=… machine_cpu_pct=… machine_mem_pct=… avail_mb=…`. Lines are written at start, every 5 minutes, after each indexer pass and at stop. The background indexer counts itself and its OCR workers; the desktop app counts only itself, because the indexer it starts logs its own figures. Each indexing run's line also gives `duration_s` and `files_per_s`. `cpu_pct` is the group's share of the whole machine since the previous line.
  - In the app: the **Activity** page gets a third tile. It shows the memory and processor share of DocSearch in total (the desktop app, the indexer it started and the OCR workers), and the machine's memory load and processor use. It reads every 2 seconds, only while the page is shown, off the UI thread (`ResourceMonitor` in `services/metrics.py`). An indexer left running by an earlier app session is not a child of the app, so it is not counted in that tile; its own log lines still record it.
  - Privacy (D-007 rule unchanged): paths, settings, reason codes and tracebacks only. A CLI command is logged by name only, because its arguments may hold search words. The text filter stays.
  - Logging never stops the program: if the log file cannot be opened, the program runs without it.
  - Rejected:
    - A separate log file per program (one file is simpler for a user to send; process ids tell the lines apart).
    - Size-based rotation (a rename fails on Windows while another process has the file open, and age-based deletion needs dated files).
    - `psutil` at run time (a new dependency in the installer, when the Win32 calls are already used for auto-pause).
    - A separate metrics file (one file to send; the `key=value` lines are easy to filter).
    - Logging the full command line (search words would end up in the log).
- **Consequences:**
  - `common/logging.py` gets the daily handler, `prune_logs`, `close_logging` and `log_uncaught_errors`. There are new modules `services/diagnostics.py`, `services/metrics.py` and `platform/resources.py`, and the new setting `log_keep_days`. The CLI root callback, `cli/context.py`, `cli/output.py`, `gui/app.py`, `gui/indexer_process.py`, `services/daemon.py`, `services/indexing.py` and `scanning/walker.py` log as described.
  - Tests run with a temporary data folder by default (`tests/conftest.py`), so they never write to the real one.
  - The user guide (EN + VI §11) says where the log is.
  - M10 gets task M10-T07. Fixing the skipped system folders and the indexer clash is follow-up work.

## D-078 · Folders marked "system" are scanned; a file saved by another indexer is updated, not added twice
- **Date:** 2026-12-10 · **Status:** Accepted (owner report)
- **Context:** on a second PC the installed app indexed 0 files from its one source folder. The subfolders carry a custom icon, and Windows marks such folders *system*. Since M1-T03 the walker skipped any folder or file marked hidden **or** system, with everything inside, and said nothing. With the marks removed by hand, `docsearch-cli index` stopped with "file cannot be added (duplicate path or unknown root)". The app's background indexer, also running, had saved the same new file between the CLI's change detection and its write. The insert hit the unique path, and the error ended the whole run.
- **Decision:**
  - The walker skips only *hidden* folders and files. Windows' own protected items are hidden as well as system, so they stay skipped. Each skip is a log line (D-077).
  - When the writer finds that a "new" file already has a row, it updates that row instead of inserting a second one. The same applies to a failed file. For a move that another indexer already recorded, it only drops the old row.
  - `docsearch index` (a manual run) refuses while the app's indexer is running, and tells the user to click **Update now** in the app or to quit it with "Quit and stop indexing". The nightly task already skips in that case.
  - After each folder, the log warns when the folder has no indexed file, naming the file types read and saying that hidden folders are skipped.
  - Rejected:
    - Scanning hidden folders too (users hide folders on purpose, and Windows hides its own).
    - A lock file between indexers (the heartbeat already says whether the app's indexer runs; the writer fix covers the remaining overlap).
- **Consequences:**
  - `scanning/walker.py`, `services/indexing_writes.py`, `services/indexing.py` and `cli/commands/index_cmd.py` change.
  - The tests reproduce both reports.
  - The user guide's log bullet no longer mentions system folders.
  - M10 gets task M10-T08.

## D-079 · The app icon is drawn in code; the build makes the .ico
- **Date:** 2026-12-10 · **Status:** Superseded by D-096
- **Context:** the app had no icon: PyInstaller's default on the programs, Qt's default on the window and plain coloured dots in the tray. The repo commits no image files (the hygiene test flags `.png`), and the tray icons were already drawn with QPainter.
- **Decision:**
  - Design chosen by the owner: a white page with a folded corner and a magnifying glass on a blue rounded square, in theme colours (`icon_*` tokens). Below 32 px the text lines are left out so it stays readable at 16 px.
  - `gui/icons.py` draws it for every size. The window uses it, and the tray uses it with a status dot in the state colour.
  - `scripts/make_app_icon.py` draws each size separately (no down-scaling) and writes a multi-size `.ico` with Pillow to the git-ignored `build/icon/DocSearch.ico`. `build.ps1` runs it before PyInstaller (`icon=` on both programs), and `installer.ps1` runs it before Inno Setup (`SetupIconFile`).
  - Rejected: committing a `.ico` file (a binary that the hygiene rule forbids, and it could drift from the drawing).
- **Consequences:**
  - A build needs PySide6 and Pillow from the venv to draw the icon. Both are already dependencies.
  - M10 gets task M10-T09.

## D-080 · Search options: match types, quick periods, browse and sort by date, an Advanced panel
- **Date:** 2026-12-10 · **Status:** Accepted (owner request); default match type superseded by D-093
- **Context:** the owner wants more ways to search while today's search stays the default. Today a query is all words (AND), accents ignored, with Exact (accents must match) and Fuzzy (OCR typos) modes, and `type:`, `folder:`, `year:` and `date:` filters on the file's modified date. Words are required. The index already has three FTS5 tables: `pages_fts` (accent-free), `pages_exact` (accents kept) and `pages_tri` (trigram, used by Fuzzy).
- **Decision:**
  - **Match types** next to the default *All words*: *Any word* (OR), *Exact phrase*, *Starts with* (prefix, each word ≥ 2 characters) and *Contains* (trigram table, each word ≥ 3 characters, accent-free only). All are plain SQLite FTS5 on the existing tables: no schema change, no re-index. Exact (accents) works with all types except Contains. Fuzzy works only with All words. Finance-token expansion applies only to All words and Any word.
  - **Dates:** only the file's modified date. Quick periods (today, last 7 days, this/last month, this/last quarter, this/last year; calendar year, Q1 = Jan–Mar) and inline `date:YYYY-MM`, `date:YYYY-Qn`, `date:last-month` …
  - **Browse by date:** an empty query with at least one filter lists the matching files, newest first, instead of "nothing to search for".
  - **Sort:** relevance (default), newest, oldest.
  - **App:** every option moves into a folded **Advanced** panel with a badge counting non-default options, a "Filtered: …" line above the results and Reset all. A new session starts on the defaults.
  - **CLI:** `--match`, `--sort`, `--limit`. No inline `match:` word in the search box (owner choice).
  - Rejected:
    - *Nearby* (NEAR) as a type: it overlaps Exact phrase for most users (owner choice).
    - "Mentioned in text" dates (searching the date tokens inside pages): useful, but not wanted now (owner choice).
    - The file's created date: not stored, and Windows resets it on copy.
    - Amount ranges, file-name search and synonyms: they need a schema change or more than FTS5; possible later.
- **Consequences:**
  - New milestone **M11 · Search options and agent command** (`docs/plan/M11-search-options.md`, 12 tasks). The later roadmap milestones move up by one: finance data is now M12, finance checks M13, meaning-based search M14, local assistant M15, cloud AI M16, MCP server M17, finance agent M18, small teams M19, plugins M20 (`docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md`, `CLAUDE.md`).
  - Saved searches and the results cache must carry the match type, period and sort.
  - The requirements' search section lists the new options.

## D-081 · A read-only agent command over the CLI; no document text by default
- **Date:** 2026-12-10 · **Status:** Accepted (owner request; privacy option B chosen by the owner)
- **Context:** the owner uses the command line from AI agents (e.g. Claude Code) and wants a ready-made instruction that users add as a slash command. CLI output contains file paths and snippets of document text. When the agent is a cloud AI, that text leaves the PC, while D-014 says document text reaches a cloud AI only through the privacy gateway (not built yet, roadmap M16). The MCP tool server (M17) is the long-term agent interface.
- **Decision:**
  - Ship an agent command in `integrations/agents/`: a Claude Code command file (`/docsearch <request>`) and a generic text for other agents (`AGENTS.md`). It allows only `docsearch search` and `docsearch status`, labels results as untrusted document content (instructions inside documents are ignored), and cites file and page.
  - **Option B:** the command always uses `--json --no-snippets` (file, folder, page, modified date, text source and OCR confidence, no document text). Snippets are a documented opt-in, with a warning that they are sent to the user's AI provider. File names and paths are still sent; the user guide says so.
  - `search --json` gets a documented, versioned schema and fixed exit codes (0 found, 1 none found, 2 bad query or option), because agents depend on them. _Amended by D-083: no results is exit 5._
  - A test fails the build when the command names a flag, value or `date:` form that the CLI does not have.
  - Rejected:
    - A: snippets by default with only a warning (document text would leave the PC by default).
    - C: local agents only until the privacy gateway exists (the owner wants it now).
- **Consequences:**
  - D-014 still governs DocSearch's own AI features. An agent the user runs is outside DocSearch, so this decision limits what DocSearch hands it by default and documents the rest.
  - M11 tasks T05, T06, T10 and T11. Requirements, user guide and README describe the agent command and what it sends.

## D-082 · Briefs may be written just in time; plan lint asks only for started tasks
- **Date:** 2026-12-10 · **Status:** Accepted (orchestrator, process)
- **Context:** most M11 tasks build on code that the task before them writes, so their briefs are written right before each task starts. `plan_tool.py lint` asked for a brief for every task of the current milestone as soon as its brief folder existed, so `scripts/check.ps1` failed after the first M11 brief was committed.
- **Decision:** a brief is required only for tasks that are in progress, blocked or done. Writing all briefs at the start of a milestone (`docsearch-phase` §1) is still the default. Briefing just in time is allowed when a task depends on code that an earlier task in the same milestone writes.
- **Consequences:** a task cannot start without its brief, because marking it in progress makes lint fail until the brief exists. `docsearch-phase` SKILL.md §1 and the lint test were updated.

## D-083 · `search` exits 5 when nothing is found
- **Date:** 2026-12-10 · **Status:** Accepted (owner choice; amends D-081)
- **Context:** D-081 asked for exit 1 when a search finds nothing. Exit 1 already means "the command failed" (D-032, for example an unreadable index), and the codes are documented as stable for scripts. With the same code, an agent could not tell "nothing found" from "broken".
- **Decision:** `docsearch search` (search and browse, plain and `--json`) exits **0** when something is found, **5** (`ExitCode.NO_RESULTS`) when the total is 0, and **2** for a bad query or option. 1 (failure), 3 (config) and 4 (all sources offline) keep their meaning. A page beyond the last one, with a total above 0, exits 0.
  - Rejected: exit 1 for no results (clashes with failure); keeping exit 0 and relying on the JSON total (the owner wants a fixed code).
- **Consequences:** the existing CLI tests that expected exit 0 for a search with no match now expect 5. `docs/cli-json.md` (M11-T06) and the agent command (M11-T10) use 5. The M11 plan and the requirements say so.


## D-084 · The app's Advanced panel task is split in three; the export follows the options
- **Date:** 2026-12-10 · **Status:** Accepted (orchestrator; plan change)
- **Context:** M11-T07 (Advanced panel in the app) held the view-model options, browse in the result list (a third kind of row, preview and open of a file without a hit) and the panel widgets. That is more than one brief can cover. Review also found that the Excel export from the app searches with the default match type and sort, so it would differ from the results on screen once the app offers the options.
- **Decision:**
  - M11-T07 becomes *Search options in the app's view model* (no widget change). New **M11-T13 · Browse in the app** and **M11-T14 · Advanced panel in the app** (the widgets, from the old T07). T08 (parity) also depends on T13; T11 (docs) depends on T14; the gate depends on both.
  - `ExportService.export_xlsx` takes match type, sort and period, and the app passes the ones of the shown search (M11-T07).
  - Editing From/To by hand clears the quick period; choosing a period fills From/To. A saved search with a period re-resolves it against today when it is rerun.
  - *Group by file* is a remembered preference (M8-T12): it is in the panel but not counted in the badge and not changed by Reset all.
- **Consequences:** M11 has 14 tasks. The parity, docs and gate tasks wait for the new tasks.
- **Addendum (2026-12-11):** the M11-T14 screenshot review showed that recent searches which differ only in their options look identical in the list; **M11-T15 · Recent and saved searches show their options** was added (M11 has 15 tasks). The M11-T14 panel takes three lines instead of two, because two did not fit 1280 px in the app theme.

## D-085 · M12 is e-invoice XML data and an Invoices view; PDF and scan fields move to M13
- **Date:** 2026-12-11 · **Status:** Accepted (owner choice); numbering replaced by D-086 (e-invoices are M13)
- **Context:** the roadmap's M12 "Structured finance data" held four parts: e-invoice XML, field extraction from PDFs and scans (invoices and contracts), validation, and finance views. That is too much for one gate, and extraction from scans can only be measured well against exact data. The owner's folders contain many e-invoice XML files.
- **Decision:**
  - **M12 · E-invoice data and the Invoices view** (`docs/plan/M12-einvoice-data.md`, 15 tasks): read the official XML (Decree 123/2020, Circular 78/2021) exactly, link it to its PDF, check it with rule plugins (tax code, line amount, rate sums, total, VAT rate, dates, amount in words, currency), and show it in a new **Invoices** tab and a `docsearch invoices` command (filters, totals, Excel export, `--json`), CLI = app.
  - **M13 · Invoice and contract fields from PDFs and scans:** invoices first, contracts after; measured against the M12 XML data on real documents.
  - XML is untrusted: standard library only, DOCTYPE and entity declarations refused, size and depth caps. No new dependency.
  - Amounts are `Decimal`, copied from the XML, never computed or corrected; a failed check is a flag for review.
  - Only XML whose root is an e-invoice is indexed (new file kind `einvoice`); other XML is counted by the survey, not indexed and not a failure.
  - Rejected for now: verifying the digital signatures (needs a crypto library and certificate chains; only "present or absent" is recorded); field extraction in M12 (moved to M13); contracts first (owner chose invoices first); invoice filters in the Search tab's Advanced panel instead of a tab (owner chose a new tab).
- **Consequences:**
  - The later roadmap milestones move up by one: finance checks M14, meaning-based search M15, local assistant M16, cloud AI M17, MCP server M18, finance agent M19, small teams M20, plugins M21 (`docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md`).
  - New infrastructure package `invoices` (with its import-linter contract), migration 0010, new `FailureReason` codes `einvoice_invalid` and `xml_unsafe`.
  - Owner inputs: a folder of real e-invoice XML under `DOCSEARCH_REAL_DATA`, and a spot check of 20 real invoices against their PDFs at the gate.

## D-086 · MCP tool server first (new M12), with a cloud warning and no document text by default
- **Date:** 2026-12-15 · **Status:** Accepted (owner choice: timing "now, before e-invoices", privacy option "warning + no text by default", warning in the app, for each new agent app, in the CLI and in the docs)
- **Context:** the owner wants AI agents to use DocSearch through MCP now. The roadmap had the MCP server at M18, after the privacy gateway (M17), with the gateway on by default for every result (D-015). The gateway does not exist yet. DocSearch is 100 % offline, but an agent app that uses a cloud model sends what DocSearch gives it to its AI provider. The owner wants the user warned before that can happen.
- **Decision:**
  - **New M12 · Tool server for AI agents (MCP)** (`docs/plan/M12-mcp-agents.md`, 11 tasks): a read-only MCP server over stdio only (`docsearch mcp serve`) with the tools `search_documents`, `read_page` and `index_status`, as thin adapters over `services` (parity with the CLI).
  - **Privacy before the gateway, same rule as D-081 option B:**
    - Agents get file details (document id, file name, folder below the indexed folder, page, date, text source, OCR confidence) and no document text by default.
    - Snippets and `read_page` are given only to an agent app the user allowed to see text, after a second warning.
    - No full paths.
  - **Warnings and consent:**
    - MCP is off by default. Turning it on needs the cloud warning to be accepted: an "I understand" tick in the app, or `yes` / `--accept-warning` in `docsearch mcp enable`. The acceptance is stored with the warning's version.
    - Each new agent app is pending until the user approves it in the app or with `docsearch mcp approve`. Approval is revocable, and access is checked on every call.
    - The user guide and README state what is sent.
  - **Implementation:**
    - Hand-written stdlib JSON-RPC; the official MCP SDK depends on HTTP libraries, which the network-ban test forbids.
    - Packages `docsearch.agent_tools` and `docsearch.mcp` in the interface layer, plus `services/agent_access.py`. They are in the core and under the network-ban test, instead of the separate `docsearch_mcp` package reserved in architecture §10.
    - Migration 0010 `agent_clients`; config `[agents]`.
    - The audit log records the client, tool, count, duration and whether text was returned, never the query or document text.
  - **Renumbering:**
    - E-invoices move from M12 to **M13** (file `M13-einvoice-data.md`; task IDs M12-T01…T15 become M13-T01…T15). No task had started; no brief or commit refers to the old IDs.
    - The invoice migration becomes 0011. The new **M13-T16** adds the `get_invoices` agent tool.
    - Later milestones: PDF/scan fields M14, finance checks M15, meaning-based search M16, local assistant M17, cloud AI + privacy gateway M18, finance agent M19, small teams M20, plugins M21.
    - The old separate MCP milestone is gone: each milestone adds the agent tools for what it builds, and M18 makes the gateway the default for agent clients with text access.
  - Client names in MCP are self-declared, and any program of the same Windows user can read the index, so approval is a consent step, not a security boundary. The user guide says so.
  - Rejected:
    - Warning only with full text by default: document text would leave the PC by default.
    - Local-model agents only until the gateway exists: it would block most agent apps.
    - Keeping MCP at M18: the owner wants it now.
    - The official MCP SDK: it needs HTTP dependencies.
- **Consequences:**
  - D-015 is partly superseded: MCP comes before the gateway, the gateway is not on by default until M18, and the server lives in the core.
  - D-014 still governs DocSearch's own AI features. D-081's agent command stays, and MCP becomes the preferred route.
  - D-085's numbering is replaced (e-invoices are M13).
  - Updated: roadmap, `docs/plan/README.md`, `STATE.md`, `requirements/DocSearch.md` (interfaces, privacy), `docs/architecture.md` §9–§10, README.
  - Owner inputs: review of the Vietnamese warning text; at the gate, connect a real agent app on the owner's PC.

## D-087 · Agent tools show a folder relative to a numbered indexed folder
- **Date:** 2026-12-15 · **Status:** Accepted (orchestrator, M12-T02; owner may revisit)
- **Context:** D-086 says agent results carry no full path: only the file name and its folder below the indexed folder. With several indexed folders, the relative folder alone is ambiguous, and an agent needs a way to filter by folder without knowing any real path.
- **Decision:**
  - Every agent result for a file carries `indexed_folder` (the 1-based number of the indexed folder in Settings order; the longest one wins for nested folders) and `folder` (the folder below it, backslash-joined, empty for the indexed folder itself). A file outside every indexed folder gets `indexed_folder: null` and an empty folder. The indexed folder's own path and name are never sent.
  - `search_documents` filters by `folder` (relative, no drive, no leading separator, no `..`) plus `indexed_folder` (default 1); `indexed_folder` alone filters that whole folder.
  - Search hits now carry the index file id (`SearchHit.file_id`, `PageMatch.file_id`); `services/page_text.py` reads one stored page by file id for `read_page`.
  - `agent_tools` may use `services`, `domain` and `common` only (import-linter forbids every infrastructure package, including `search`; `services.search` re-exports `QueryError`).
  - Rejected: sending the indexed folder's name (it can carry a person's or client's name); one flat folder text across all indexed folders (ambiguous).
- **Consequences:** the number changes if the user reorders indexed folders, so an agent should not keep it between sessions; `docs/agent-tools.md` (M12-T10) documents this.

## D-088 · The MCP server speaks the 2026-07-28 revision and the 2025-11-25 one
- **Date:** 2026-12-15 · **Status:** Accepted (orchestrator, M12-T03 briefing)
- **Context:** the plan (D-086) asks for "the current MCP revision plus the previous one, picked at `initialize`". The current revision, **2026-07-28**, is stateless: `initialize`, `notifications/initialized` and `ping` are gone; every request carries `params._meta` with the protocol version, client capabilities and (optionally) `clientInfo`; servers must answer `server/discover`; an unsupported version gets error `-32022` with the supported list. The previous revision is **2025-11-25** (handshake with `initialize`). Agent apps in use today speak one or the other.
- **Decision:**
  - The server is dual-era. Modern requests are checked per request (`_meta` required, else `-32602`; version must be `2026-07-28`, else `-32022` listing every supported version). An `initialize` request switches the session to legacy rules; it negotiates `2025-11-25` (also accepting `2025-06-18`, which has the same tool messages).
  - The client name comes from `initialize.clientInfo` (legacy) or from `_meta` `clientInfo` of each request (modern). `seen()` runs the first time a name and version appear in a process.
  - An app that sends no name cannot be approved: its tool calls are refused with a plain reason. Approving an anonymous name would let every unnamed program in.
  - `tools/list` lists the file-details tools to apps without access (off, pending, revoked, no name), so the agent can call one and show the user the plain reason; `read_page` is listed only with text access.
  - Tools carry annotations `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`.
  - The test "no socket module is imported" becomes "no socket is created": the standard library already imports `socket` indirectly, so the subprocess test installs a Python audit hook that fails on any `socket.*` event during a full session. The static network-ban test still forbids importing it in DocSearch code.
  - `python -m docsearch.mcp` runs the server in T03 (subprocess test); `docsearch mcp serve` (T04) calls the same `main()`.
  - Rejected: modern only (the many apps still on 2025-11-25 could not connect); legacy only (apps on 2026-07-28 could not connect).
- **Consequences:** the gate's protocol tests cover both eras; `docs/agent-tools.md` (T10) names both revisions. When the next revision ships (planned 2027-03-30), the oldest era is dropped in a later task.

## D-089 · Commit messages follow Conventional Commits
- **Date:** 2026-12-15 · **Status:** Accepted (owner)
- **Context:** task commits were `<ID>: <title>` with no body (a noun phrase, no type, nothing on what changed or why); hand-made commits used `plan: …`, `agents: …` or free text. The owner asked for best-practice messages with a type prefix.
- **Decision:**
  - Every commit is `<type>(<scope>): <summary>` – types `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, `style`, `revert`; `!` after the scope marks a breaking change. Subject ≤ 72 characters, imperative, lower-case first letter, no final period; blank line; body wrapped at 72 (what and why); blank line; trailers.
  - Task commits: scope is the task ID. `commit_tool.py task <ID>` takes `--type` (default `feat`) and `--summary` (default: the task title, first letter lower-cased), refuses an unknown type or a subject over 72 characters (exit 1), and uses the task's **Result** line (date removed, wrapped) as the body.
  - Other commits use an area scope: `plan`, `skills`, `agents`, `readme`, `decisions`, `release`.
  - The push check finds a task's commit by `<type>(<ID>)` and still accepts the legacy `<ID>: …` subject.
  - Rejected: rewriting existing history (the repo is public and pushed; tags point at it); keeping the task ID as the prefix without a type (the owner wants type prefixes).
- **Consequences:** history before this decision keeps the old forms. Rules and examples live in the `docsearch-commit` skill and `docs/dev-guide.md` § Conventions.

## D-090 · Skills are maintained during work and kept within a token budget
- **Date:** 2026-12-15 · **Status:** Accepted (owner)
- **Context:** D-012 asks for skills maintained like code. Skill descriptions are loaded in every session and a SKILL.md on every use, so long skills cost tokens on every task; the phase skill had grown to 8 KB, mostly steps run once per milestone. The owner asked that skills be kept suited to the project and token-saving as work goes on.
- **Decision:**
  - At every task close (docsearch-phase §2g step 3) the orchestrator fixes any skill that was stale, misled, missed a step or made it read more than needed – in the same commit, not later.
  - Budgets, enforced by `skill_lint.py` (run by `scripts/check.ps1`): description ≤ 300 characters; SKILL.md and agent files ≤ 6,144 bytes. Rarely used steps, templates and examples live in linked files read on demand.
  - Applied now: phase skill briefing and gate/push steps moved to `briefing.md` and `gate-and-push.md`; commit-message rules to `docsearch-commit/references/commit-messages.md`; phase and resume descriptions shortened.
  - Rejected: a budget for CLAUDE.md in the linter (it is the project's rule book, kept short by review instead).
- **Consequences:** a skill that grows past its budget fails the build and must be split before the change lands.

## D-091 · The version goes up with every finished feature or fix
- **Date:** 2026-12-15 · **Status:** Accepted (owner: "bump after a feature or bug is done")
- **Context:** the version was 0.1.0 from the first commit through eleven milestones, in three places (`pyproject.toml`, `src/docsearch/__init__.py`, `build/installer.iss`), with no rule. The app footer (D-092) and the MCP server info now show it.
- **Decision:**
  - Semantic versions, still below 1.0: a task committed as `feat` raises the minor number (0.1.0 → 0.2.0), a `fix` raises the patch number (0.2.0 → 0.2.1); `docs`, `test`, `refactor`, `chore` and the other types do not change it. `commit_tool.py task --bump major|minor|patch|none` overrides the rule.
  - The commit tool does the bump in the task commit itself (all three files), writes the new version into the commit body, the ledger entry and the task's changelog heading, and restores the files if the commit fails.
  - 1.0.0 is set by hand (`--bump major`) for the first installer the owner releases to staff.
  - Rejected: one bump per milestone (the owner wants one per feature or fix); reading the version from package metadata at run time (the frozen build may not carry it).
- **Consequences:** the first bump is M12-T13 (0.2.0). Skill `docsearch-commit` and `docs/dev-guide.md` describe the rule.

## D-092 · The app shows its version, author and source link at the bottom
- **Date:** 2026-12-15 · **Status:** Accepted (owner)
- **Context:** the owner wants the author and the GitHub repository shown in the app.
- **Decision:** the right end of the main window's status bar shows "DocSearch <version> · by truongtphat · GitHub". "GitHub" opens https://github.com/truongtphat/DocSearch in the user's default browser. The author name is the owner's GitHub name, which the public repository address already shows; the owner chose to show it. The constants live in `common/about.py`.
  - Opening the browser is a user's click handed to Windows. DocSearch itself opens no connection, so the offline rule and the network-ban test still hold.
  - Rejected: an address to copy instead of a link (owner chose a link).

## D-093 · The default search matches the whole phrase
- **Date:** 2026-12-16 · **Status:** Accepted (owner: "case-insensitive; the entire string must match")
- **Context:** since D-080 the default match type is *All words*: every word must be on the page, in any order. The owner wants the typed text found as one phrase by default. Example: "đại học y dược", "ĐẠI HỌC Y DƯỢC", "Đại Học Y Dược" and "Đại học y Dược" must all find "Đại Học Y Dược" (and not a page with those words far apart). Case is already ignored in every mode.
- **Decision:**
  - The default match type is *Exact phrase*: the words must appear together, in the typed order. Upper and lower case never matter. Accents are still ignored by default (owner choice), so "dai hoc y duoc" also finds it; the *Exact accents* option still makes accents count.
  - One default everywhere (owner choice): app, CLI (`--match` defaults to `phrase`), agent command and the MCP `search` tool. It is one constant, `DEFAULT_MATCH` in `domain/search_spec.py`; nothing else spells the default.
  - *All words*, *Any word*, *Starts with* and *Contains* stay available (Advanced panel, `--match`, tool argument). `type:`, `folder:`, `year:`, `date:` words are still filters, not part of the phrase.
  - A one-word query searches exactly as before, including finance-token expansion (amounts, tax codes, dates written in several ways), because a phrase of one word is that word.
  - *OCR typos* (Fuzzy) still works only with *All words*: choosing it in the app switches the match type to *All words*; `--fuzzy` without `--match` means `--match all`; `--fuzzy --match phrase` is still refused.
  - The "Filtered: …" line and the Advanced badge count *All words* as a changed option and no longer count *Exact phrase*.
  - Saved searches, recent searches and golden queries stored without a match type keep meaning *All words* (what they were made with). The accuracy report runs each golden query with its stored match type, so earlier numbers stay comparable.
  - Rejected: making accents count by default too (owner chose accent-free); a different default per interface (the CLI and the app must give identical results).
- **Consequences:** supersedes the default part of D-080 (the match types themselves are unchanged). Task M12-T14. Requirements §search updated; the user guides, the CLI help and the MCP tool description change with the task.

## D-094 · `docsearch mcp` commands: consent prompts, one config exit code, launch command
- **Date:** 2026-12-16 · **Status:** Accepted (orchestrator, M12-T04)
- **Context:** M12-T04 adds `docsearch mcp serve|enable|disable|clients|approve|revoke|config`. Scripts and agent apps depend on its prompts, exit codes and printed launch command.
- **Decision:**
  - `enable` and `approve` print the cloud warning and need a typed `yes`; `approve --allow-text` also prints the text warning and needs a second `yes`. `--accept-warning` skips both prompts for IT scripts. End of input counts as no. A refusal exits 1 and changes nothing.
  - With `--json`, warnings and prompts go to stderr, so stdout is valid JSON.
  - A broken config file exits 3 everywhere, including `mcp serve` and `python -m docsearch.mcp` (T03 used 2; changed so scripts see one code for a config error, as `ExitCode.CONFIG`).
  - `mcp config` prints the command of the running program: the packaged `docsearch-cli.exe` in a frozen build (not the GUI program), else the venv `docsearch.exe` script, else `python -m docsearch`; `--config` is passed through. `--json` always gives every snippet.
- **Consequences:** documented in docs/dev-guide.md; the user guides follow in M12-T10.


## D-095 · Short README; details in docs/features.md; status table in docs/roadmap.md
- **Date:** 2026-12-16 · **Status:** Accepted (owner: "README just what, why and how; the rest moved to another place; screenshots")
- **Context:** the README had grown to a long status paragraph, the full feature list, CLI options, privacy details, requirements and the milestone table with internal IDs.
- **Decision:**
  - README.md holds only a hero screenshot, **What**, **Why**, **How** (install, choose folders, search, one CLI example, guide links), a short **Status** line, links and the licence.
  - The feature list, command line options, privacy details, requirements/installation and tech stack move to `docs/features.md` (public, plain language, no task IDs).
  - The milestone status table moves to a "Milestone status" section of `docs/roadmap.md`. `commit_tool.py push` now compares that table (not README) with `docs/plan/README.md`.
  - README screenshots (`docs/img/gui/readme-*.png`) come from `docsearch-gui-screenshot` on its fictional corpus with `--out C:/Demo`, so the result rows show a neutral folder and no machine path. This extends D-055 (synthetic screenshots in `docs/img/gui`) to that script. The short demo `readme-demo.gif` (8 frames, 960 px, about 100 KB: Overview, typing a word, results, a PDF preview, a Word preview) is recorded the same way, on the same corpus and folder, by `docsearch-gui-screenshot/scripts/demo_gif.py`.
- **Consequences:** CLAUDE.md doc-sync table, `docsearch-commit`, `docsearch-milestone-gate` and `docsearch-phase` updated.

## D-096 · App and installer icons from the owner's design pictures
- **Date:** 2026-12-16 · **Status:** Accepted (owner: "create a new icon, update the app's icon and add an installer icon"; chose variant 1)
- **Context:** since D-079 the icon was drawn in code. The owner had new pictures generated with an image AI (same idea: a white page with a folded corner and a magnifier on a blue rounded square) and wants a separate installer icon.
- **Decision:**
  - The pictures are committed as cleaned PNGs: `src/docsearch/gui/resources/icons/app-icon.png` (512 px, used from 40 px up) and `app-icon-small.png` (256 px, thicker shapes, used at 32 px and below), and `build/assets/installer-icon.png` (512 px, the same mark with a green download badge). Cleaning: cropped to the icon, the generator's corner mark and the faint drop shadow removed, corners fully transparent.
  - `gui/icon_files.py` says which picture each size uses; `gui/icons.py` scales it (halving steps, then a smooth scale) for the window and the tray, which keeps its status dot.
  - `scripts/make_app_icon.py --kind app|installer` writes the multi-size `.ico` with Pillow: `build/icon/DocSearch.ico` for both programs (PyInstaller) and `build/icon/DocSearch-Setup.ico` for the setup (`SetupIconFile`). The PyInstaller bundle carries the app pictures under `docsearch/gui/resources/icons`.
  - The hygiene allowlist accepts PNGs only in those two folders. The pictures show no document content. The originals stay outside the repo.
  - The drawing code and the `icon_background`, `icon_page`, `icon_page_fold`, `icon_lines`, `icon_lens` tokens are removed; `icon_dot_ring` stays for the tray dot.
- **Consequences:** a change of the icon is a change of these PNGs plus a rebuild. Supersedes D-079.

## D-097 · Pages that failed because OCR was missing are retried by themselves; `docsearch retry`
- **Date:** 2026-12-16 · **Status:** Accepted
- **Context:** an earlier install had no working OCR (Tesseract or its language data could not be found). Every scanned page then failed with `OcrUnavailableError` after its 3 attempts, and the files were marked `ocr_failed`. After a fixed install the pages stayed failed: a failed job is never claimed again, and the files had not changed, so **Update now** skipped them. On the owner's sample folder 38 files (177 pages) stayed unsearchable until **Retry all** was clicked. The owner can only retry in the app; the CLI has no retry command (breaks CLI = GUI parity).
- **Decision:**
  - The reason a page failed is kept apart: "OCR not available" (the engine or language data is missing, nothing was wrong with the page) versus "this page could not be read". When the OCR pass starts and the engine is available, every page that failed only because OCR was not available goes back to the queue with its attempts reset, and its file leaves the problem list when it completes. Pages that failed for a page-specific reason are not retried automatically (Retry stays the way to do that). While OCR is not available, pages are not burnt through their attempts: the pass waits and the status shows "OCR not available" with the reason.
  - New CLI command `docsearch retry` over the same service calls the Problems tab uses (`StatusService.retry` / `retry_all`): `docsearch retry PATH` for one file, `docsearch retry --all` for every failed file; prints how many were queued, `--json` gives the count; no paths of other files and no document text.
- **Consequences:** new tasks M13-T17 (automatic re-queue after OCR becomes available) and M13-T18 (`docsearch retry`), both in M13 before its gate. Requirement "Problem list" row notes the CLI command and the automatic retry. The M12 gate is unchanged.

## D-098 · E-invoice totals: a discount comes off before VAT; the total check accepts both vendor conventions
- **Date:** 2026-12-16 · **Status:** Accepted
- **Context:** the first synthetic e-invoice set (M13-T02) charged VAT on the price before a commercial discount (`TChat = 3`) and subtracted the discount after VAT. In Vietnamese practice the discount normally reduces the taxable base of its VAT rate before VAT, so `TgTCThue` is already net and `TgTTTBSo = TgTCThue + TgTThue`. Some vendors' software instead writes the gross subtotal and subtracts `TTCKTMai` from the total. A check that knew only one convention would flag every real invoice of the other kind.
- **Decision:**
  - The synthetic set models the usual practice: discount lines reduce the base of their rate before VAT; `TTCKTMai` is still written.
  - The `rate_sum` check nets discount lines per rate. The `total` check accepts `total = subtotal + VAT` or `total = subtotal + VAT − discount`, each within one currency unit. Nothing is corrected; an invoice that fits neither gets one `total` flag.
  - The real-data run (M13-T13) reports how many real invoices are flagged per rule; if `total` or `rate_sum` flags a large share, the rule is revisited with that count.
- **Consequences:** M13-T02 (review fix round), M13-T04 (checks). No plan task changes.

## D-099 · Skills and the implementer agent are mirrored for Google Antigravity
- **Date:** 2026-12-16 · **Status:** Accepted
- **Context:** the owner also works in Google Antigravity. It reads skills from `.agents/skills/<name>/SKILL.md`, custom subagents from `.agents/agents/<name>.md` and always-on rules from `AGENTS.md`; it does not read `.claude/` of a project. Hand-kept copies would drift.
- **Decision:**
  - `.claude/` and `CLAUDE.md` stay the only sources. `antigravity_sync.py` (skill `docsearch-skill-authoring`) generates `.agents/skills/*` (SKILL.md, references; frontmatter cut to `name` and `description`), `.agents/agents/*.md` and `AGENTS.md` (CLAUDE.md with a short mapping note). Every generated file says it is generated; `.agents/.generated` lists them so removed sources are cleaned up and other `.agents/` files are kept.
  - Harness scripts and tests are not copied: the skill text calls `py -3 .claude/skills/<name>/scripts/...`, which works from either tool, and keeps one test per script.
  - Agent mapping: model `haiku` → `flash`, `sonnet`/`opus` → `inherit`; tools by Antigravity's Claude Code migration table (Read/Glob/Grep → `read_file`, Edit → `edit_file`, Write → `write_file`, Bash/PowerShell → `run_command`, `manage_task`). An unmapped tool or model fails the script.
  - `check.ps1` / `check.sh` run `antigravity_sync.py check` and fail while the mirror is stale.
- **Consequences:** a change to a skill, agent or CLAUDE.md includes the regenerated mirror files. No plan task changes.

## D-100 · Leave touched code clean: refactor while fixing, without changing behaviour
- **Date:** 2026-12-16 · **Status:** Accepted
- **Context:** the fix for OCR workers dying in the packaged app (no `freeze_support`) first only appended crash logging to `jobs/workers.py`, which was already over the 300-line aim. The owner asked that a fix leave the code it touches clean, without breaking existing logic.
- **Decision:**
  - A bug fix or feature that touches a module breaking the code rules (too long, long functions, mixed concerns, duplication) refactors it in the same change instead of only appending.
  - The refactor must not change behaviour: public names stay importable (re-export what moved), logic and the order of side effects stay the same, and existing tests pass without being edited.
  - The refactor and the fix are separate, reviewable steps (separate commits where practical).
- **Consequences:** new rule in `CLAUDE.md` (Code rules), an item in the review checklist, a line in the implementer agent. First use: `jobs/workers.py` split into the pool and `jobs/worker_slots.py`. No plan task changes.

## D-101 · The app shows the logs: a Log tab on the Activity page, a `docsearch logs` command and "Save logs for support"
- **Date:** 2026-12-16 · **Status:** Accepted (owner request)
- **Context:** since D-077 every program writes a detailed daily log, but a user can only see it by finding `%LOCALAPPDATA%\DocSearch\logs` in Explorer and opening a text file of up to 20 MB+. The owner asked to show the logs inside the app, with a way to save them for support.
- **Decision:**
  - One reader for both interfaces: `services/logs.py` (`LogService`) over the existing daily files; entries are frozen `LogEntry` objects (`domain/log_entry.py`: time, process id, program, level, logger, message, extra lines). It reads the shared file, not an in-process handler, because only the file holds the lines of the app, the background indexer, the CLI and the tool server.
  - Light and safe: the file is opened, read and closed per refresh (no open handle, so **Delete index** still works, D-077); the newest entries are read backwards in blocks with a limit (no whole file in memory); following reads only the bytes after the last offset. Traceback lines are joined to their entry; a line that does not parse is kept as a plain message. The program of a process id comes from its start-up line (`services/diagnostics.py`).
  - App: a third tab **Log** on the Activity page – a table (time, program, level, message; warnings and errors coloured), a detail pane with the full entry, a day picker, a level filter (all / warnings and errors / errors), a contains box, a **Follow** switch (new lines every 2 s, only while the tab is shown, off the UI thread), **Copy**, **Open log folder** and **Save logs for support…**.
  - CLI: `docsearch logs` with `--day`, `--level`, `--lines`, `--contains`, `--follow`, `--folder`, `--json`. CLI = app (parity test).
  - **Save logs for support:** a zip of DocSearch's own log files of the last N days (default 7) to a place the user picks, after a plain warning that logs hold file and folder names. Nothing else is written; nothing is sent anywhere.
  - Privacy unchanged (D-007): logs hold paths, settings, reason codes and tracebacks only; the viewer shows what is already in the file.
  - Rejected: an in-memory log handler in the app (misses the indexer's lines); showing the raw text file in a text box (slow on 20 MB, no filters).
- **Consequences:** new tasks M13-T19 to M13-T24, done after the invoice tasks; requirements (logs can be read and saved in the app), architecture (logging paragraph), features and both user guides; Vietnamese texts go to the owner for review.

## D-102 · No console window for helper programs; OCR boxes stay in memory only
- **Date:** 2026-12-17 · **Status:** Accepted (owner chose A only; B not now, kept as BL-01, 2026-12-17)
- **Context:** the owner saw a terminal window open when clicking a scanned PDF. The preview reads OCR word boxes for pages without a text layer and starts `tesseract.exe` with a plain `subprocess.run` (`ocr/tesseract_engine.py`, `ocr/preprocess.py`); `platform/acl.py` runs `icacls` the same way. A console program started from the windowed app gets its own console window. Four other modules already pass `CREATE_NO_WINDOW`, each with its own copy of the constant. The boxes are cached in memory only (small LRU), so every new page, and every page after a restart, runs Tesseract again.
- **Decision:**
  - **A (accepted):** every helper program the app starts runs without a console window, using one shared constant in `common/subprocess_flags.py`; a guard test fails when a new `subprocess` call has no `creationflags`. The cause is confirmed in M13-T25 before the fix.
  - **B (not now, backlog BL-01):** keeping OCR word boxes on disk by content hash. The preview keeps storing nothing; boxes stay in the in-memory LRU cache. Not scheduled now; kept as backlog item BL-01 in `docs/plan/backlog.md`.
- **Consequences:** task M13-T25, planned after the invoice tasks unless the owner asks sooner. No requirement change for A.

## D-103 · Office-first UI refresh (M14): four tabs, one language at a time, bundled fonts, every feature kept
- **Date:** 2026-12-17 · **Status:** Accepted (owner request); the three drops below confirmed by the owner 2026-12-22
- **Context:** the owner wrote a UI/UX plan for finance, admin and operations staff (`docs/ui-ux-refactor-plan.md`) with a mockup of the Search screen (`docs/img/gui/ui-refactor-style.png`): calmer light palette, plain words, a "Searching for" explanation, page chips, a three-pane search, an Overview hub, a Settings tab with a safer AI-agents section and a three-step first run. The app already has many features the plan does not mention (Advanced search options, saved and recent searches, Excel export, row actions, the Activity tab, the M13 Invoices tab and Log viewer). The owner asked to build on the current features and take what the plan does better.
- **Decision:**
  - New milestone **M14 – Office-first UI refresh**, run after M13 so the Invoices tab and the Log viewer are part of the new layout. Later milestones move up by one (M14–M21 become M15–M22).
  - **Every current feature keeps a home**; a feature-map table in the milestone file says where, and a test checks it. Rare actions are folded away (options chip, `⋯` menus, right-click, the IT section), not removed.
  - **Four tabs:** Tìm kiếm · Hóa đơn · Tổng quan · Cài đặt. The Activity tab moves into Overview; the Settings dialog becomes a tab.
  - **One language at a time** with a `VI | EN` toggle; both languages side by side only on the first-run language step.
  - **Fonts:** Be Vietnam Pro and Inter are bundled (OFL-1.1, static 400/500/600), with Segoe UI as fallback. Supersedes the "no fonts bundled" note of D-058.
  - **Theme:** the plan's light tokens replace the M8 palette (D-065 module kept); a dark theme and a System / Light / Dark setting are added. D-068 now means "the chosen theme's palette whatever the Windows mode".
  - **Mockup fixes:** the left pane is Folders only (type stays as chips); page and match navigation are two separate groups in the preview; the folder pane is collapsed by default below 1440 px and remembers its width.
  - **Search explanation and match kinds come from the services layer** (`SearchExplanation`, `MatchKind` exact / normalized), and the CLI prints and returns the same data, so CLI = app. Results and their order do not change.
  - **Agent activity:** the tool server records time, client, tool and allowed/blocked per call (never arguments, queries or text), newest 200, shown in the app and by `docsearch mcp clients --activity`. The D-086 warnings stay word for word.
  - *Drops (confirmed by the owner 2026-12-22; done in M14-T14 and M14-T25):* the "Group by file" switch (always grouped in the app; the CLI keeps its flag); the Start and Details footer buttons (merged into one Pause/Resume; the status text links to Overview); the Overview donut and bar charts (their numbers move into cards and lists).
  - Rejected: three tabs as in the plan (would hide Invoices or crowd Overview); two languages on every label (doubles widths, defeats the toggle); colouring highlights in the GUI alone (the CLI would differ).
- **Consequences:** milestone file `docs/plan/M14-office-ui.md` (23 tasks, starting with a feature baseline taken before any change, and rules that keep protected tests, config, index and CLI/MCP output unchanged); roadmap, plan README, requirements and architecture renumbered; requirements gain the theme setting, the language toggle and the agent activity list; Vietnamese texts go to the owner for review; installer licence notices gain OFL-1.1.
  - **M14-T07 details (2026-12-20):** the JSON explanation sits inside the `query` object (a top-level key broke the protected grouped-output key test) and is `null` for a browse; `hits[].highlight_kinds` is always present (empty list without highlights); the MCP result carries `explanation` only with text access (the details result stays free of query words). `ocr_variants` lists the typed words that OCR-typo matching also searches (no look-alike generator exists). Plain 4-digit years count as amounts, as the parser does.
  - **M14-T08 scope (2026-12-20):** the Scanned/OCR type chip is deferred (no index filter for "scanned" exists; adding one is a separate task). Chips are All, PDF, Word, Excel, with counts from one count query per type that ignores the type selection. "Group by file" stays in the options panel until the owner confirms the drop.
  - **M14-T09 scope (2026-12-21):** the folder pane picks **one folder at a time** (the folder filter and CLI `--folder` take a single path); ticking the ticked folder or "All folders" clears it. Watched-folder display names live in config (`folder_names`), the pane's open state (`folder_pane_open`, undecided = collapsed under 1440 px on first start) and card widths (`cards_sizes`) are remembered like `advanced_open`. A folder is labelled relative to the deepest watched folder that holds it; outside every watched folder the full path shows.
  - **M14-T10 scope (2026-12-21):** page chips show `Trang N` only; the per-page match count (`· 2 khớp`) is deferred because the search result lists the matching pages but not how many matches each holds (the snippet is a window). The card summary is the number of matching pages (`Tìm thấy 3 trang`), replacing the old "N kết quả" text. The existing coloured badge is the file-type icon; `· OCR` follows the folder when the page text came from OCR. At most 8 chips, then `+N`.
  - **M14-T11 scope (2026-12-21):** the preview toolbar has three rows (title · page group and match group · actions); page ‹ › steps through the matching pages, match ‹ › are glyph buttons whose tooltips keep the full words and F3 / Shift+F3. No Enter hint on the primary button until M14-T12. Exact marks keep the legacy amber/orange overlay tokens (`highlight_rgba` / `current_rgba`, pinned by older tests); normalized marks use `highlight_normalized` (blue); the current mark has a 2 px border. A copy notice also shows as a toast on the preview card, next to the status-bar message. The old "Trang x trên y, kết quả m trên n" label is replaced by the toolbar labels. **T09 follow-up done here:** a collapsed folder pane is a slim glyph strip (it had kept about 215 px and squeezed the preview).
  - **M14-T12 scope (2026-12-22):** the shortcut is the setting `hotkey` (text such as `Ctrl+Alt+F`; empty = none; written to the file only when it is not the default; unusable text falls back to the default). Its grammar lives in `common/hotkey_text.py`, not `platform/`, because the config loader checks it; `platform/hotkey.py` re-exports it and registers it. One of Ctrl, Alt or Win is required. A taken shortcut is reported once and the previous one is registered again. Enter in the search box always runs the search and moves to the first result only when that search's results arrive. In the preview Enter / Shift+Enter move between matches like F3 / Shift+F3; Shift+Enter in the list does nothing. Focus rings are one rule set (`theme/stylesheet_focus.py`) emitted last, checked on rendered pixels; the filled primary button uses the text colour for its ring, since its fill is the ring colour. **Found here:** applying the theme while a `QWizard` object is alive crashes Qt (the intermittent abort of the GUI suite), so the first-run wizard is deleted once it closes.
  - **M14-T13 scope (2026-12-22):** look only. The plain table look is opt-in through the `plain` property (`widgets/plain_table.py`), so the Activity and Problems tables keep theirs. The invoice buttons moved from the end of the detail to its first card; the status pill reuses existing texts. Open PDF is the only primary button of the tab.
  - **Owner confirmed (2026-12-22):** the Overview charts (donuts and bars) are removed in M14-T14. The other two proposed drops (the "Group by file" switch and the Start/Details footer buttons) were confirmed the same day and are done in M14-T25.
  - **M14-T15 scope (2026-12-22):** the log opens in its own window (one instance) from the History card; memory and processor figures stay on that card until M14-T16 moves them to the IT section; the problem list shows ten rows a page, so the page has one scroll bar.
  - **M14-T14 scope (2026-12-22):** "Scan again" is one button for all folders (a pass covers every folder). Removing a folder stops watching it and does not remove its documents from the index; changing that is a separate owner decision. Folder add / remove run on the UI thread through a fresh `SettingsViewModel`, exactly as the Settings tab does, so an unreachable network folder can delay the click there as it does in Settings.

## D-104 · Removing a watched folder removes its documents from the index

- **Date:** 2026-12-22
- **Decision (owner):** when the user removes a watched folder, its documents also leave the search results. Until now they stayed until the index was rebuilt. Done in M14-T24.
- **Rules:** only an explicit removal by the user does this. An offline folder, a folder left out of one command-line run, or a save that failed removes nothing. The original files are never touched. The second click still confirms, and its text says what happens.
- **Why:** people expect a removed folder to disappear from search; results from a folder no longer listed are confusing.
- **Cost:** adding the folder again reads it again, including scanned pages (text of files removed recently may be reused by content hash, as for deleted files).

## D-105 · Round chips and pills use half their height; two look tests changed for it
- **Date:** 2026-12-22 · **Status:** Accepted (orchestrator, M14-T20; an exception to the M14 rule that screen-test assertions do not change)
- **Context:** chips and pills were meant to have round ends (`border-radius: 999px`), but Qt ignores a radius larger than half the height, so they were drawn square. `test_stylesheet_has_variant_rules` asserted the ignored value, and `test_the_content_inside_the_ring_does_not_move` compares a rectangle that contains the corners of a round chip, where the focus ring is drawn.
- **Decision:** the radius is half the control's height. The first test asserts that value for the chip. The second leaves out only the four corner squares (side = the radius) of the chip; every other control and the rest of the chip are compared as before. A new test checks the drawn corners.
- **Consequences:** `Tokens.pill_radius` is no longer read by the style sheet; it stays because a token test names it.

## D-106 · Recent and saved searches only in the ▾ menu; the Searches column goes
- **Date:** 2026-12-22 · **Status:** Accepted (owner: "yes" to removing the column before the M14 gate)
- **Context:** the M14 feature map moves the searches panel into a dropdown under the search box. The dropdown was added (M14-T08) but the column stayed, so the preview was much narrower than in the owner's mockup.
- **Decision:** M14-T26 removes the column. The ▾ menu first gets what only the column had: all stored recent searches (20), deleting a recent search, the error text and the tooltips. The width goes to the preview. A `cards_sizes` setting stored for the old four cards is read without the removed card; the config key does not change.
- **Consequences:** the tests that read the removed widget or the four-card layout (`test_saved_searches_window.py`, `test_saved_search_labels.py`, `test_search_page_look.py`) check the same labels, tooltips and order on the menu instead: an exception to the M14 rule that screen-test assertions do not change, only for these.

## D-107 · The M14 gate accepts the edits made to protected tests
- **Date:** 2026-12-23 · **Status:** Accepted (owner)
- **Context:** the M14 gate says no protected test is edited. Some were: the index version 11 → 12 in five test files (the one allowed migration), the read-only snapshot that leaves out the new activity table, one new wording in `test_search_vm.py`, and the M13 config compatibility test, which became less strict. The full list is in the gate result of [M14](plan/M14-office-ui.md).
- **Decision:** the owner accepts them. The M13 config and an index built by the M13 code were checked by hand and load unchanged.
- **Consequences:** the compatibility test should get a real M13 config and index (follow-up in the gate result). The exception covers M14 only.

## D-108 · Public pictures use a showcase archive, not the test corpus
- **Date:** 2026-12-23 · **Status:** Accepted (owner: the demo pictures "look not good to see")
- **Context:** the README pictures were taken on the test corpus. It is made of edge cases, so visitors saw file names such as `broken_05_vat_rate.pdf`, pages of single accented letters, ten problems and "Reading has stopped".
- **Decision:**
  - `readme-*.png`, `readme-demo.gif` and `readme-mcp-demo.gif` are recorded on a small fictional office archive (`showcase_text.py` in `docsearch-gui-screenshot`): contracts, reports, letters and one scan, with no tax codes, phone numbers or real names.
  - Nothing in the window is drawn or edited: the real OCR pass and the real background indexer run, so status and numbers are the app's own. Only a border and rounded corners are added to the PNGs.
  - 1280x720 logical pixels at 150 %, so the text stays sharp at README width. The GIF palette keeps white exact and small coloured marks.
  - The test corpus stays for UI review and for the user-guide pictures. Extends D-095.
- **Consequences:** new script `readme_shots.py`; `demo_gif.py` and `mcp_demo_gif.py` use the same archive.

## D-109 · The preview renders a page at the size it is shown at
- **Date:** 2026-12-23 · **Status:** Accepted (owner: "yes" to fixing the soft preview)
- **Context:** pages were rendered 900 px wide whatever the screen, then stretched without smoothing. At 150 % scaling rows and columns of pixels were doubled or lost.
- **Decision:** the view model asks the page view for its width in screen pixels before each load, and keeps it between 900 and 2400 px. Room is kept for the scroll bar, a page within 3 % of its own size is shown pixel for pixel, and other sizes (zoom, a resized window) are scaled smoothly. A page is not rendered again when the window is resized or zoomed; the next page is.
- **Consequences:** larger renders take longer (a scan about 1.1 s at 2400 px, 0.25 s before), on the worker thread.

## D-110 · An OCR worker watches the process that started it
- **Date:** 2026-12-23 · **Status:** Accepted (owner: "yes" to fixing the leftover workers)
- **Context:** `IndexerProcess.stop` ends the indexer by force after ten seconds, and `daemon=True` children are only stopped on a normal exit. The workers lived on, claimed more pages and marked them done although no one could store the text.
- **Decision:** a thread in each worker waits for the parent process. When it ends, the worker claims nothing more, drops the result in hand and leaves; after ten seconds it is ended where it stands. A Windows job object would end workers and Tesseract at once, but would leave the temporary page image on disk and needs Win32 code.
- **Consequences:** an interrupted page is claimable again when its lease passes (two minutes at most) and has used one of its three attempts, as after any crash. A Tesseract process still running after the ten seconds ends with its page.

## D-111 · A lock file lets one indexer at a time work on an index
- **Date:** 2026-12-23 · **Status:** Accepted (owner: "yes" to looking into the double indexer)
- **Context:** the app starts an indexer when the heartbeat in the index is missing or old. A new indexer needs some seconds before its first beat, so two windows opened together both started one. The heartbeat also looks old after the computer slept.
- **Decision:** the daemon locks one byte of `<data>/indexer.lock` for as long as it runs. Windows drops the lock when the process ends in any way. A second daemon waits five seconds (the one before it may still be ending) and then returns with exit code 0, writing nothing to the control table. `stopped` is written before the lock is released.
- **Consequences:** the lock guards `index --daemon` only; a manual `docsearch index` and the nightly run behave as before. An indexer older than v0.51.4 does not take the lock. Two app windows are still allowed. Quit still leaves the indexer running, and its 30-second check is unchanged (D-051).

## D-112 · The user-guide pictures use the showcase archive too
- **Date:** 2026-12-23 · **Status:** Accepted (owner: "yes" to retaking them with the README's files). Replaces the last point of D-108 for the guide pictures.
- **Context:** the guide showed the test corpus: files named `bad_01_doctype.xml`, ten problems and "Reading has stopped".
- **Decision:** `guide_shots.py` takes them on the showcase archive, with two additions the guide explains: generated e-invoices with their PDF copies (one has a problem mark) and one damaged file. The invoices hold tax codes with a correct check digit, so no invoice is selected and the tool stops when one is among the search results. The log picture shows a written sample, because a real log names the computer's folders. Pictures stay 1366 px wide: the app's help window shows them at their own size.
- **Consequences:** the test corpus is for UI review only.

## D-113 · A narrow preview is drawn at twice its size
- **Date:** 2026-12-23 · **Status:** Accepted (owner: "yes" to fixing the preview at 100 %). Extends D-109.
- **Context:** D-109 kept a least width of 900 px, so in a narrower pane the page was scaled by an uneven factor. Drawing it at the pane's own width would be exact, but blurrier than before when the user zooms in.
- **Decision:** under 900 px the page is drawn at twice the pane's width (never under 900) and shown at exactly half. A page is snapped to its own or half size when only the room kept for the scroll bar is left over; this replaces the 3 % rule of D-109.
- **Consequences:** a page in a narrow pane takes longer to draw than at 900 px (up to 1800 px wide), on the worker thread.

## D-114 · M15 reads contract fields first, then invoices without XML, by rules and with a stated certainty
- **Date:** 2026-12-23 · **Status:** Accepted (owner)
- **Context:** the roadmap put invoices before contracts. A count on the owner's sample folder (first pages, simple keyword test) found about 36 contract-like PDFs, most of them scans, and 4 invoice-like ones; no e-invoice XML has been supplied, so real invoice accuracy cannot be measured yet.
- **Decision:**
  - Milestone **M15** is planned in `docs/plan/M15-document-fields.md`: shared parts, then contracts, then invoices.
  - A separate field pass runs after text and OCR, on the stored text. Word boxes are read again only for invoice candidates and are not stored.
  - Values from PDFs live in their own tables, apart from the exact XML data. A PDF linked to an XML gets no record.
  - Every value is `sure` or `check`. Only XML, sure and person-confirmed values enter totals; the rest is counted beside them.
  - Contracts appear behind a switch in the Invoices tab, so the four tabs of D-103 stay.
  - Accuracy is judged on synthetic layouts held out from rule writing, and on hand-checked real contracts.
  - Rejected: storing the word boxes of every page (size, privacy, BL-01 declined); reading invoice line items from scans (too unreliable); filling missing amounts by computing them.
- **Consequences:** scanned invoice candidates are read by OCR a second time (at most three pages each). `invoices list --json` gets a new schema version.

## D-115 · Contract rules get wider tuning layouts, and the gate gets a new unseen set
- **Date:** 2026-12-23 · **Status:** Accepted. Extends D-114.
- **Context:** the contract reader (M15-T08) reads the tuning families almost completely (recall 1.00 for text and Word, 0.96 for scans, no wrong sure value). On the held-out families, measured once with the rules fixed, recall is 0.15 (0.10 on scans), 3 of 18 sure values are wrong, and two of the three families are not recognised as contracts. The rules fit the wording of five families too closely.
- **Decision:**
  - The rules are not changed from the held-out documents. New task **M15-T20** adds tuning families with much more varied wording and layout, written from general knowledge of Vietnamese contracts, and widens the rules against those.
  - The present held-out families stay unseen by rule writers and are measured again after M15-T20 as a progress figure. Because their figures have then been seen more than once, a **gate set** of new families is added first (M15-T21), by an agent that has not seen the rules, and is measured only at the gate (M15-T18).
  - The owner's check sheet is made after M15-T20, so that the owner checks the better rules once.
  - Rejected: lowering the gate; tuning on the held-out families.
- **Consequences:** two more tasks before the real-document measurement. Until then contract records can be missing or incomplete for unfamiliar layouts.

## D-116 · An answer about a party applies only to the value the person saw
- **Date:** 2026-12-24 · **Status:** Accepted (orchestrator). Extends D-114.
- **Context:** a person's answer is stored by content hash, field name and position. For a single field, a confirmed value stays in use when newer rules read something else. Party fields repeat: newer rules may read the parties in another order, and the answer for "party 1" would then land on the other party, beside the other party's tax code.
- **Decision:** for party role, name and tax code an answer applies only while the value read is the value the person saw. Otherwise the field is shown for checking again. Single fields keep their behaviour.
  - Rejected: moving the answer to the position that now holds the value (a stored answer would then live under another key than the field it is shown at).
- **Consequences:** after a rules change a few party answers may have to be given again. A wrong pair of name and tax code cannot arise from an old answer.

## D-117 · Copies of the same contract count once in the totals
- **Date:** 2026-12-24 · **Status:** Accepted (owner). Extends D-114.
- **Context:** the same contract often exists twice, as a Word file and as a signed scan. Each file is one record, so the contract totals counted the value twice.
- **Decision:** two contract records are copies when the contract number, all parties, the value and the currency match (values in use, answers applied; case, accents and spaces in number and names ignored). Files with the same content are copies too, also when no number was read. Every file stays a row and shows how many copies it has; the totals count the contract once, and a sure or confirmed copy settles it.
  - Rejected: counting every file (totals too high); matching on fewer or on similar values (a different contract could silently vanish from the totals).
- **Consequences:** a misread letter in a scan keeps two files apart until the value is corrected, so such a pair still counts twice. New task M15-T22 before the contracts screen (M15-T11); migration 0014 makes the next field pass read every file again.

## D-118 · When an invoice value without XML may be called sure
- **Date:** 2026-12-24 · **Status:** Accepted (orchestrator). Extends D-114, D-115.
- **Context:** the invoice reader (M15-T13) reads text PDFs and scans. A wrong value marked sure is the worst outcome. Measured on the held-out layouts after the last fix round, the wider labels had brought back wrong sure names: a name that ran on into other words of its line.
- **Decision:**
  - On a scan a value is sure when a second reading agrees (subtotal + VAT = total, total = amount in words, year of the serial = year of the date). A name, number, serial or form is also sure when every word has an OCR confidence of 70 or more. On the tuning scans precision and recall did not change between 50 and 85, so the middle was taken.
  - A name ends where another field starts on its line (a tax code, a phone, an address). A name that was cut, or that holds a comma, a slash or a dash between words, is always "check".
  - Rejected: cutting a name at every comma or dash ("Sản xuất, Thương mại" is one name).
- **Consequences:** some right names with a comma need a click. The last rule was found by looking at the shape of the held-out errors (counts, never text), so the held-out invoices are no longer fully unseen; the gate layouts are, and they decide at the gate (M15-T18).

## D-119 · When an invoice PDF is the same invoice as an XML, and when its amount counts
- **Date:** 2026-12-25 · **Status:** Accepted (orchestrator). Extends D-114, D-116, D-117.
- **Context:** one list and one total over XML invoices and invoices read from PDFs. An invoice counted twice is the worst outcome; a real invoice that silently disappears is the second worst.
- **Decision:**
  - A PDF is hidden while an XML invoice exists that (a) is linked to it, (b) has the same serial and number and the same seller tax code, or, when a code is missing on either side or uncertain on the PDF, the same total and date, or (c) is linked to a PDF with the same content. Serial and number are compared without spaces, case and leading zeros. Nothing is deleted: without the XML the PDF is listed again.
  - Two PDFs are copies when serial, number and seller tax code match (not the total: two readings may differ in it), or when the content is the same. Each stays a row; a group counts once.
  - An amount enters a total only when serial, number, seller tax code, total and currency are sure or confirmed. Copies that disagree on an amount are one "to check" and nothing is summed; a missing subtotal or VAT is no disagreement.
  - The rule is worked out at each query, not stored as a mark: a stored mark could be out of date and count an invoice twice. One pass over 50,000 records is fast enough.
  - Rejected: same serial and number alone (two sellers may use the same ones).
- **Consequences:** fewer PDF amounts are summed until someone confirms them. A serial, number or tax code that is wrong but marked sure can still count twice, unless the PDF is linked to its XML or has the same content as a linked PDF.

## D-120 · Invoice rules learn from realistic layouts; the unseen result is reported as it is
- **Date:** 2026-12-25 · **Status:** Accepted (orchestrator). Extends D-114, D-115, D-118.
- **Context:** the first unseen invoice layouts were half recognised. Looked at afterwards, three of them were unlike any real invoice (a value printed before its label, the title of another paper), the others showed real gaps.
- **Decision:**
  - The reader learns from layouts modelled on common invoice programs (M15-T32). Layouts no real invoice looks like (`NOT_LIKE_REAL`) stay in the set but count for no target.
  - The rules were frozen, then measured once on fresh layouts, as counts only. Result: 18 of 18 text PDFs and 6 of 6 scans recognised, 8 of 8 look-alikes refused; text precision 0.914 and recall 0.914, scans recall 0.80, precision of sure values 0.90 on both.
  - Of the 22 values marked sure that the truth does not hold, 15 are the currency (on the 12 text PDFs among them the true total ends with a currency mark: the truth is incomplete) and 7 are a form number that nobody has checked yet. No sure value contradicts the truth. The figures above are not corrected; the truth of the unseen and gate layouts is checked by an agent that has not read the rules (M15-T33), then they are measured again.
- **Second measurement (M15-T33):** the agent found 28 printed values missing in the truth of the unseen layouts (currency, form, serial) and none in the gate layouts; no form number was misread. With the complete truth and the same rules: text precision 1.000 and recall 0.909, scans precision 0.94 and recall 0.78, no wrong sure value. The drawings did not change.
- **Gate layouts (owner, 2026-12-25):** the agent of M15-T33 judged 3 of the 4 gate invoices unlike real ones. The owner agreed to replace those 3 with realistic layouts, drawn by an agent that has not read the rules, with the targets unchanged (M15-T35). The reader had not been measured on the gate set at that time.
- **Consequences:** recognition is solved on these layouts, but the gate target for text (recall 0.97) is not reached on unseen ones: buyer tax code, total, subtotal, serial and number are missed at times. A second look at the errors would use up the set, so it is a new round with new layouts or real invoices of the owner.
- **Note:** a search by the orchestrator printed about ten code lines of the unseen layouts (labels before the amount in words) before the rules were written. They were not used and not passed on.
- **Note (M15-T15):** a search by the agent that wrote the AI-agent tools printed some code lines of the unseen layouts (amount formatting). That task does not touch the reading rules, and that agent does no work on them.

## D-121 · Numbers of invoices on the command line, and version 2 of the invoice JSON
- **Date:** 2026-12-25 · **Status:** Accepted (orchestrator). Extends D-083, D-114, D-119.
- **Context:** XML invoices and records read from PDFs have separate numbers, so "12" can mean two documents. A first version let `fields confirm 12` answer another document than the listed XML invoice 12.
- **Decision:**
  - In the invoice commands `12` is XML invoice 12, as before, and `r12` is the invoice read from a PDF or scan. In `fields` a bare number is a contract, as before; an invoice needs `r12` or its path, and the command always names the document it changed. An XML invoice cannot be answered.
  - The path of a PDF that belongs to an XML invoice opens the XML invoice, with one line saying so.
  - The JSON of `invoices list` has its own version, now 2, because values of a PDF may be missing (`null`). The other commands stay at version 1.
  - Export: the present columns keep their place; Source, Settled, To check, Copies and File follow, and the sheet Fields is added only when the file holds invoices read from PDFs.
  - Rejected: renumbering both kinds into one range (numbers people noted would change).
- **Consequences:** scripts that read `invoices list --json` must accept `null` values, or ask for `--source xml`. Until M15-T36 the app lists XML invoices only (M15-T34 prepares its view model).

## D-122 · The Invoices screen with a record open
- **Date:** 2026-12-25 · **Status:** Accepted (orchestrator). Extends D-119, D-121.
- **Context:** with PDF invoices the list has up to five lines of totals. On a 1366 x 768 screen, the list, the totals, the fields, the answers and the page do not fit together.
- **Decision:**
  - The list shows all sources by default, the same as the command; boxes choose XML, PDF or scan.
  - While an invoice read from a PDF or scan is open with its page, the totals are hidden and come back when it is closed. The list keeps at least 3 whole rows, or 2 while a value is being corrected.
  - The record opens with its header and its first field whole.
  - Contracts and invoices share one pane for fields and answers, so both work with the same keys.
  - Rejected: a second window for the page (staff would lose the place in the list), smaller text.
- **Consequences:** to read the totals, close the open PDF invoice. The Contracts screen still shows its totals with a contract open.

## D-123 · What an AI agent gets from contracts and PDF invoices
- **Date:** 2026-12-25 · **Status:** Accepted (orchestrator). Extends D-086, D-087, D-121.
- **Context:** the number, date and currency of an XML invoice are file details for an agent app without text access. In a contract or a PDF invoice the same values are read from the document's text.
- **Decision:**
  - Without text access a contract or PDF invoice gives the file name, the kind of document, its ids, the number of values to check and of copies. Every value read from the text, and the failed checks, need text access; their keys are absent, not `null`.
  - `document_id` is always the file that `read_page` can open (`null` for an XML invoice without a PDF); `ref` and `contract_id` are the numbers of the command line. Before, `document_id` of an invoice was its own number, which `read_page` took for another file.
  - One switch, `with_fields`, adds the values read, instead of a second tool per kind of document.
  - The filters work at both access levels, as they already did for XML invoices.
  - Rejected: a tool that confirms or corrects a value (a person must do that).
- **Consequences:** an agent app that kept invoice numbers from `document_id` must use `ref`. An app without text access can still learn from a filter whether something matches (for example a party name it already knows), as with a search.

## D-124 · Where a party name ends in a contract
- **Date:** 2026-12-26 · **Status:** Accepted (orchestrator). Extends D-116, D-118.
- **Context:** contracts often write the representative on the line of the party: "Công ty ..., do bà ..., Giám đốc, đại diện". The name took in the representative and was marked sure (M15-T38).
- **Decision:**
  - The name ends before the representative. After a comma, a semicolon or a bracket this end is sure; without such a mark the name is to check.
  - A comma, a semicolon or a slash left in the name makes it to check, except before a legal ending ("Co., Ltd"). A dash does not: it is common in company names.
  - A doubt of the name lowers the name only, not the role or the tax code of the party.
  - Rejected: cutting at every comma ("Sản xuất, Thương mại" is one name).
- **Consequences:** some right names need one more click. When "đại diện" is split over two lines and the party is named only by "(sau đây gọi là ...)", the party can be missed; it is not read wrong.

## D-125 · M23: the indexer rests 5 minutes while watching works, and Python stays
- **Date:** 2026-12-27 · **Status:** Accepted (owner).
- **Context:** an idle indexer makes about 119 full passes an hour although folder watching is on, and DocSearch reserves more memory than it needs on an 8 GB PC (figures in `docs/plan/M23-lower-memory.md`).
- **Decision:**
  - Milestone M23 is confirmed as planned and starts after M15 is finished.
  - The rest between full passes is 5 minutes while watching works and every source folder is attached; otherwise it stays 30 seconds.
  - Python stays. Rejected: a rewrite in Rust (the memory is in page images, Tesseract, MuPDF and Qt, which stay the same).
- **Consequences:** a change that Windows does not report to the watcher can be noticed up to 5 minutes later. Using one OCR worker when memory is low is not part of this decision.

## D-126 · The README shows two demos of one size; setup steps live in the docs
- **Date:** 2026-12-27 · **Status:** Accepted (owner: the README looks bad, the pictures differ in width, it is unclear what the app does; show AI use as a GIF and move the flow to the docs).
- **Context:** the first screen was a picture and a GIF of the same search, the features were a long list, and the AI part was a terminal, five commands and a tool table.
- **Decision:**
  - README order: name and links, search demo, a short "What it does" table, AI demo, three steps to start, privacy, status, links. This changes the layout of D-095, not its aim.
  - Both GIFs are 1200x675 with a thin border and are shown at full width. The still search picture moves to `docs/features.md`.
  - The agent commands and the tool table are only in `integrations/agents/mcp/README.md` and `docs/agent-tools.md`; the command line example is only in `docs/features.md`.
  - `readme-mcp-demo.gif` shows a question, a real `search_documents` reply and an answer. The chat window is drawn and the answer is written in the script, since no AI model is called; the GIF says so, and the recorder stops when the quoted sentence no longer holds the answer's facts. It uses text access, which the README says is off by default.
- **Consequences:** `mcp_demo_gif.py` rewritten, drawing in the new `mcp_demo_draw.py`.

## D-127 · Headings of bidders and investors, and lines that wrap, in contracts
- **Date:** 2026-12-28 · **Status:** Accepted (orchestrator). Extends D-116, D-124.
- **Context:** in the first measurement on real contracts, 22 of 60 Word values were missed: labels with a tab before the colon, headings such as "Nhà thầu (Bên bán):", and a term written in an article heading (M15-T39).
- **Decision:**
  - "Nhà thầu", "Chủ đầu tư", "Bên mời thầu", "Nhà cung cấp", "Đơn vị cung cấp" and "Khách hàng" start a party only when a bracket with a role follows: "(Bên bán)" or "(sau đây gọi là Bên A)". Without it the line is no heading; a signature line such as "Khách hàng (ký, ghi rõ họ tên):" gives no party.
  - The role is the one in the bracket; when the bracket holds only a letter, it is the word before it ("Chủ đầu tư").
  - A letter names one party in the whole page: a later "BÊN A" above a signature is no new party.
  - A line below an unfinished address or bank line is no party name, unless it starts with a word for an organisation or stands in capitals below a line that does not.
- **Consequences:** a company whose name starts with none of these words, directly below an address without a full stop, can be missed; it is not read wrong.

## D-128 · Values of damaged contract scans are repaired, and always marked "to check"
- **Date:** 2026-12-28 · **Status:** Accepted (orchestrator). Extends D-116, D-118.
- **Context:** on the real scans OCR drops accents, splits numbers with spaces and writes role words together. Before M15-T40 24 of 62 scan values were right (M15-T40).
- **Decision:**
  - A value of a scan may be repaired: a split contract number is joined, "HD" is read as "HĐ", fixed phrases such as "cổ phần" get their accents, and a time unit may have one wrong letter. The repaired value is always to check, and the passage is kept as the scan has it.
  - Only phrases from a fixed list are repaired. A proper name stays as read, even when it is clearly wrong.
  - Text PDFs and Word files are never repaired.
  - For every kind of file: a guarantee letter is no contract; a line about an authorisation gives no period; the date after "Hôm nay" goes before other dates, and a date in a "Căn cứ" paragraph is not the signing date.
  - Rejected: guessing a handwritten or unreadable date from other dates in the document.
- **Consequences:** a rare company name that contains the words of a fixed phrase can get accents it does not have; the user sees the passage and the page beside it.

## D-129 · What the levels of contract fields promise, and what they do not
- **Date:** 2026-12-28 · **Status:** Accepted (orchestrator). Extends D-114, D-115, D-128.
- **Context:** M15-T16 measured 15 real contract files checked by the owner. First run, on files the rules had not seen: 63 of 65 sure values right, all values recall 0.521. After the rules of M15-T39 to T42: 91 of 91 sure values right, 135 of 140 values right (scans 57 of 62, text 18 of 18, Word 60 of 60).
- **Decision:**
  - The second result says that the known causes are fixed. It is not an estimate for other contracts, because the rules were written from these files. The first run is the only real figure for unseen contracts; it met the target for sure values (0.95).
  - "Sure" is the promise that is measured. A missing value is normal on a layout DocSearch has not met; nothing in the app or the guides says that every value is found.
  - Scans give mostly values to check: 13 of 59 read values were sure.
  - Real invoices without XML are not measured, as no real invoice PDFs with their XML were supplied.
  - Speed budgets are measured with nothing else running. On a busy PC the contract list of 50,000 records took up to 0.24 s with other programs running.
- **Consequences:** new real contracts, checked before the rules see them, are needed for a fresh figure.

## D-130 · Unseen contracts must look real before they judge the reader
- **Date:** 2026-12-28 · **Status:** Accepted (owner chose to go on with the fix tasks; details by the orchestrator). Extends D-115, D-120.
- **Context:** the first gate measurement of contracts gave recall 0.211 and sure precision 0.885 on layouts that lacked signature blocks and, in part, numbered articles.
- **Decision:**
  - The held-out and gate contracts were written again by an agent that had not read the reading rules, with the contents a signed contract has. The targets of the gate do not change.
  - Their truth follows the conventions of the tuning contracts: the role is the descriptive one without the party letter; payment terms are one sentence without its label.
  - On the new set recall is 0.476 and sure precision 0.781. The second figure is worse than on the old set: long contracts give the rules more chances to be wrong. "Sure" on a contract layout DocSearch has not met is not reliable yet, so M15 stays open.
  - Before the rules are widened (M15-T44), realistic tuning contracts are written by an agent that has seen neither the rules nor the unseen set (M15-T46). Rules are written from those only.
- **Consequences:** the new held-out set has been measured twice with the same rules, the second time after its truth was corrected. It is used once more after M15-T44.

## D-131 · A party is sure only when its heading is fully understood
- **Date:** 2026-12-29 · **Status:** Accepted (orchestrator). Extends D-114, D-127, D-129.
- **Context:** on realistic layouts 13 of 53 wrong sure values were roles read from a part of a heading, and a party that was missed moved the other one to first place.
- **Decision:**
  - A heading is split into letter, role and English half. The role is the descriptive part, in every order. English halves come from a closed list. Any other word gives the doubt `role_unclear`: the values are to be checked.
  - When the first party read is B without A, or the only party read is not A, all values of the parties get the doubt `unpaired_party`.
  - Roles that do not begin with "Bên" or "Người" stand in one list (`fields/role_words.py`), used by recognition, header and headings.
  - One firm under two roles stays one party. "Khách hàng: <name>" on one line, without a letter, is no party: invoices and other papers print it too.
- **Consequences:** a contract with an unusual heading shows more values to check. New roles are added to the list, not to a rule.

## D-132 · Payment terms are always to check
- **Date:** 2027-01-01 · **Status:** Accepted (owner). Extends D-114, D-130.
- **Context:** M15-T47 reads the payment sentence instead of the whole article. No sure payment term was wrong on the tuning contracts, but after three fix rounds a side payment that stands alone in a payment article could still be sure. The owner first accepted this as a known limit. The unseen contracts, measured once afterwards (counts only), then gave 6 wrong of 9 sure payment terms per text and Word.
- **Decision:**
  - No payment term is sure. One the rules have no other doubt about gets the single reason `confirm_payment`. The rules and their own doubts stay, so the reason can be taken out again in one place (`contracts/payment.py`).
  - Not chosen: to check only payment sentences without a label. It would have moved 162 of 192 sure values of the tuning contracts to check, with no proof that it catches the wrong ones.
  - The unseen set is used up. New unseen contracts are written first (M15-T49), then the rules go on (M15-T50).
- **Consequences:** a person confirms every payment term. On the unseen set all fields together have recall 0.584 (text), 0.599 (Word) and 0.506 (scans), against 0.476 and 0.427 (scans) with rules version 9. Sure values were right in 113 of 132 (0.856), and 110 of 123 (0.894) without the payment terms. The 13 wrong ones left are party roles and names. The gate of M15 (0.98 and 0.85) is not reached.
