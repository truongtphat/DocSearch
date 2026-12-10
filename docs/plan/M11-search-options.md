# M11 – Search options and agent command

**Goal:** more ways to search, without changing the default. Next to today's search (all words, accents ignored, optional Exact and OCR-typo modes), the user can pick a match type (any word, exact phrase, starts with, contains), browse files by modified date with quick periods and quarters, and sort by date. In the app every option sits in a folded **Advanced** panel. The command line gets the same options and a stable JSON output, and a ready-made slash command lets a user's own AI agent search DocSearch read-only, without document text by default. Owner request (D-080, D-081).
**Gate:** every match type, date option and sort gives identical results in the CLI and the app (parity test); golden queries for each new type and date filter pass in the accuracy harness, and recall of the default search does not drop; a search with a new type stays within the M2 speed budget on the performance corpus; the JSON output matches its documented schema and exit codes; every flag and filter named in the agent command exists in the CLI (test); app screenshots show the Advanced panel folded and open; `scripts/check.ps1` passes.
**Status:** Done (2026-12-11)

## Design (D-080, D-081)

**Match types** – SQLite FTS5 on the existing tables, no schema change, no re-index:

| Type | CLI | Query built | Table | Exact (accents) | Fuzzy | Finance tokens |
| --- | --- | --- | --- | --- | --- | --- |
| All words (default) | `--match all` | `a AND b` | `pages_fts` / `pages_exact` | yes | yes | yes |
| Any word | `--match any` | `a OR b` | `pages_fts` / `pages_exact` | yes | no | yes |
| Exact phrase | `--match phrase` | `"a b"` | `pages_fts` / `pages_exact` | yes | no | no |
| Starts with | `--match prefix` | `a* b*` (each word ≥ 2 characters) | `pages_fts` / `pages_exact` | yes | no | no |
| Contains | `--match contains` | trigram match (each word ≥ 3 characters) | `pages_tri` | no (accent-free only) | no | no |

A combination that is not allowed (e.g. Contains + Exact) is a `QueryError` with a plain message in the CLI; in the app the checkbox is disabled. Quoted phrases inside the query keep working in every type. No inline `match:` word (owner choice).

**Dates** – the file's modified date only (the only file date in the index):
- Existing `date:` / `year:` and From/To boxes stay.
- Quick periods: today, last 7 days, this/last month, this/last quarter, this/last year (calendar year, Q1 = Jan–Mar). Inline: `date:2024-03`, `date:2024-Q3`, `date:last-month`, `date:this-quarter` …
- **Browse by date:** an empty query with a date (or other) filter lists the matching files, newest first, instead of "nothing to search for".
- **Sort:** `--sort relevance|newest|oldest` (default relevance; browse defaults to newest).

**App** – one search box; a link **Advanced ▾ (n)** opens a panel with Match, Accents must match, Include OCR typos, Date (quick period + From/To), Type, Folder, Sort, Group by file, and **Reset all**. `(n)` counts options that differ from the defaults; a "Filtered: …" line above the results names them. A new session starts on the defaults; the panel remembers only whether it was open.

**CLI and agents** – `--match`, `--sort`, `--limit N`, `--no-snippets` (file, page, date, source and OCR confidence; no document text). `--json` gets a documented, versioned schema and fixed exit codes (0 found, 5 none found, 2 bad query or option; D-083). The agent command (`integrations/agents/`: a Claude Code command file and a generic `AGENTS.md` text) allows only `docsearch search` and `docsearch status`, always uses `--json --no-snippets` unless the user opts in to snippets (with a warning that they are sent to the AI provider), labels results as untrusted document content, and cites file + page.

## Tasks

- [x] **M11-T01 · Match types in the search engine**
  - **Files:** `src/docsearch/domain/search_spec.py`, `src/docsearch/search/query.py`, `src/docsearch/search/fts.py`, `src/docsearch/search/engine.py`, `src/docsearch/search/file_groups.py`, `src/docsearch/index/search_queries.py`, tests
  - **Depends on:** M10-T09
  - **Do:** a `MatchType` enum (all, any, phrase, prefix, contains) next to `SearchMode`; the query builder makes the FTS5 text for each type (table above); minimum lengths for prefix (2) and contains (3); not-allowed combinations raise `QueryError`; finance-token expansion only for all/any; contains runs on `pages_tri`; ranking stays BM25; highlights mark the matched text for prefix and contains.
  - **Done when:** unit tests per type (Vietnamese with and without accents, quoted phrase inside, short words refused, not-allowed combinations, finance values only expanded for all/any); engine tests on the synthetic corpus return the expected pages per type, grouped and ungrouped; the default search's results are unchanged (existing tests untouched and passing); `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – MatchType (all, any, phrase, prefix, contains) in the engine and service; contains runs on pages_tri; prefix ≥ 2 and contains ≥ 3 characters; not-allowed combinations raise QueryError; finance tokens only for all/any; prefix and contains highlights; default search unchanged (existing tests untouched). Seed note: unicode61 already splits HD2024-0015, so the contains-only test uses the part 015. CHECK OK.

- [x] **M11-T02 · Quick periods and quarters**
  - **Files:** `src/docsearch/search/query.py` (or a new `search/periods.py`), `src/docsearch/domain/search_spec.py`, tests
  - **Depends on:** M11-T01
  - **Do:** `date:` accepts `YYYY-MM`, `YYYY-Qn`, `today`, `last-7-days`, `this-month`, `last-month`, `this-quarter`, `last-quarter`, `this-year`, `last-year`, resolved to From/To days against an injected "today" (no clock in pure code); a `Period` enum the app and the CLI share.
  - **Done when:** tests for every period on fixed dates, including year and quarter boundaries (1 Jan, 31 Mar, 1 Oct, 31 Dec) and leap years; bad values raise `QueryError` naming the accepted forms; `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – Period enum (8 quick periods) in domain; search/periods.py resolves date: values YYYY-MM-DD[..], YYYY-MM, YYYY-Qn and period words against an injected today (QueryParser(today=...), called only for date:); QueryError moved to search/errors.py (re-exported); bad values name the accepted forms; year 0 refused cleanly (fix round 1). CHECK OK.

- [x] **M11-T03 · Browse by date and sort**
  - **Files:** `src/docsearch/search/engine.py`, `src/docsearch/search/file_groups.py`, `src/docsearch/index/search_queries.py`, `src/docsearch/domain/search_spec.py`, tests
  - **Depends on:** M11-T02
  - **Do:** an empty query with at least one filter lists files (paged in SQL by `mtime_ns`, newest first) instead of raising; an empty query without filters still raises "nothing to search for"; `SortOrder` (relevance, newest, oldest) for every search; browse rows have no snippet.
  - **Done when:** tests for browse (date only, folder only, type + date, no filter → error), paging, and each sort order with ties; the browse query uses an index (EXPLAIN QUERY PLAN test, add the index in a migration only if missing); `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – Browse: no words + a filter lists files with pages (search/browse.py run_browse, index/browse_queries.py SqlBrowseStore), newest first, paged in SQL, no snippet; no filter still raises. SortOrder relevance/newest/oldest on run_search and run_file_search (fixed ORDER BY texts; fuzzy tier after exact). Migration 0008 files_mtime_idx (EXPLAIN test); scope SQL shared in index/scope_sql.py; schema-version test bookkeeping 7→8. CHECK OK.

- [x] **M11-T04 · Search service, saved searches and results cache**
  - **Files:** `src/docsearch/services/search.py`, `src/docsearch/services/saved_searches.py`, `src/docsearch/search/results_cache.py`, `src/docsearch/index/` (saved-search columns, new migration), tests
  - **Depends on:** M11-T03
  - **Do:** the service request carries match type, period and sort; saved searches store them (old saved searches load as All words / relevance); the results cache key includes them.
  - **Done when:** tests: a saved "Any word, last quarter, newest" search comes back identical; an old saved search still loads; two searches that differ only in match type or sort never share a cache entry; `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – SearchOptions (match, sort, period) in domain; SearchService search/search_files take match, sort, period (period = base dates, inline date wins, injected today) plus is_browse/browse; saved/recent searches store options (migration 0009, old rows load as defaults; recent dedupe includes options); OpenService.remember_files caches browse rows at page 1, each search replaces the cache (tested); hit/snippet helpers moved to services/search_support.py. CHECK OK.

- [x] **M11-T05 · CLI options**
  - **Files:** `src/docsearch/cli/commands/search_cmd.py` (or where `search` lives), `src/docsearch/cli/output.py`, tests
  - **Depends on:** M11-T04
  - **Do:** `--match all|any|phrase|prefix|contains`, `--sort relevance|newest|oldest`, `--limit N`, `--no-snippets`; a search with no words but a filter browses; plain-text output shows the match type and period used. Use skill `docsearch-cli-command`.
  - **Done when:** CLI tests for each option, bad values (exit 2 with a plain message), browse, and `--no-snippets` printing no document text; `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – docsearch search: --match, --sort, --limit (1-100), --no-snippets (no text in plain or JSON); no words + filter browses (is_browse/browse, open N opens file at page 1); Options line when not default; bad values exit 2. Results carry the filters used. Flat printer moved to search_flat.py. Existing CLI tests unchanged. CHECK OK.

- [x] **M11-T06 · Stable JSON output and exit codes**
  - **Files:** `src/docsearch/cli/output.py`, `docs/cli-json.md` (new), tests
  - **Depends on:** M11-T05
  - **Do:** a documented, versioned JSON shape for `search --json` (schema version, query echo without text in logs, total, results with file, folder, page, unit, modified date, source text/OCR, OCR confidence, snippet or null) and `status --json`; exit codes 0 found, 5 none found, 2 bad query or option, others unchanged (D-083).
  - **Done when:** a test validates real output against the documented shape for every match type, browse and `--no-snippets`; exit-code tests; the doc and the code agree (test reads the field list from the doc); `scripts/check.ps1` passes.
  - **Result:** 2026-12-10 – 2026-12-10 – search --json (pages, files, browse) and status --json carry schema_version 1; search echoes the query and options; every result has file name, folder and modified date (file_mtime_ns on PageMatch/SearchHit); docs/cli-json.md is the contract, checked against real output for every match type, browse and --no-snippets; search exits 5 when nothing is found (D-083). Files: cli/output.py, cli/commands/search_*.py, status_cmd.py, domain/models.py, index/search_queries.py, services/search_support.py, docs/cli-json.md, tests. Deviation: three exact key-list tests and the GUI parity exit check updated for the added keys / exit 5 (forced, brief said they would pass unchanged). One fix round (modified-date value test).

- [x] **M11-T07 · Search options in the app's view model**
  - **Files:** `src/docsearch/gui/viewmodels/search_vm.py` (+ new `search_contract.py`, `search_options.py`), `src/docsearch/gui/viewmodels/saved_searches_vm.py`, `src/docsearch/services/export.py`, `src/docsearch/gui/actions.py`, `src/docsearch/gui/i18n/*.toml`, tests
  - **Depends on:** M11-T04
  - **Do:** the search view model holds match type, accents, OCR typos, quick period (kept in step with From/To), type, folder and sort, and sends them to the service, recent and saved searches and the Excel export; it counts the options that differ from the defaults, describes them ("Filtered: …"), names the controls that are not allowed now (with the tooltip text) and resets them all. No widget change (split, D-084).
  - **Done when:** view-model tests (badge count, Reset all, period ↔ From/To, disabled combinations, options sent to search, grouped search, recent, saved and export; a saved "Any word, last quarter, newest" search reruns with them); the default request is unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – the search view model holds match, accents, OCR typos, quick period (fills From/To; hand-edited dates clear it), type, folder and sort as one OptionsState; badge count, Filtered line, disabled controls with tooltip keys and Reset all (gui/viewmodels/search_options.py, pure); search, grouped search, recent, saved searches and the Excel export carry match/sort/period; protocols moved to search_contract.py (re-exported); [advanced] texts EN + VI draft. One fix round: options always passed (no default-skipping helper); old test fakes take the new keyword parameters. CHECK OK.

- [x] **M11-T13 · Browse in the app**
  - **Files:** `src/docsearch/gui/viewmodels/search_vm.py`, `src/docsearch/gui/widgets/result_list.py`, `src/docsearch/gui/widgets/result_delegate.py`, preview/open wiring, `src/docsearch/gui/i18n/*.toml`, tests
  - **Depends on:** M11-T07
  - **Do:** an empty search box with a filter (or a quick period) lists the matching files, newest first or in the chosen sort, as file rows (name, folder, type, modified date, pages) without snippets; the preview shows page 1; Open opens the file at page 1; the results title counts files. An empty box without a filter still clears the list (D-080, D-084).
  - **Done when:** view-model tests (browse with a date, a type, a folder; no filter → cleared; paging; sort) and widget tests (rows drawn, preview and open of a browsed file); `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – a blank search box with a filter (type, folder, dates, quick period) or a filters-only query lists the matching files in the app, newest or oldest first: SearchService.browse_hits returns each file as a SearchHit on unit 1 with an empty snippet (browsed_hit), so list, preview (page 1, no match lookup without words) and open work unchanged; browse rows show folder and modified day; message 'N files, newest first' / 'No files match these filters.'; export of a browse refused (error.export_browse); blank-box browse not recorded as recent. Page loading moved to gui/viewmodels/search_loading.py. Review passed first round. CHECK OK.

- [x] **M11-T14 · Advanced panel in the app**
  - **Files:** `src/docsearch/gui/views/filter_bar.py` (and a new `gui/views/advanced_panel.py`), `src/docsearch/gui/views/search_page.py`, settings for the open/closed state, `src/docsearch/gui/i18n/*.toml`, tests
  - **Depends on:** M11-T07, M11-T13
  - **Do:** the filter row becomes a folded **Advanced ▾ (n)** panel: Match, Accents must match, Include OCR typos, Date (quick period + From/To kept in step), Type, Folder, Sort, Group by file, Reset all; not-allowed combinations disabled with a tooltip; "Filtered: …" line above the results; a new session starts on the defaults, the panel remembers open/closed. Texts in VI and EN (split from M11-T07, D-084).
  - **Done when:** widget tests (folded by default, opens, badge and Filtered line follow the view model, disabled controls carry their tooltip, Reset all, keyboard reachable, open/closed remembered); the layout fits 1280 px; screenshots via `docsearch-gui-screenshot` folded and open; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – the filter row is one line (Advanced ▾ (n), Export, Save); the toggle folds out the panel (gui/views/advanced_panel.py, advanced_rows.py) with Match, Accents, spelling, Sort, Group by file, Modified period + From/To, PDF/Word, Folder, Reset all, drawn from the view model; disabled controls carry their tooltip; Filtered line above the results; advanced_open remembered in the settings. Three lines instead of two to fit 1280 px (measured 1204/1191 px open). Screenshot skill adds <lang>-search-advanced.png; screenshots reviewed EN + VI. Follow-up M11-T15 (recent list shows options). Review passed first round. CHECK OK.

- [x] **M11-T15 · Recent and saved searches show their options**
  - **Files:** `src/docsearch/gui/views/saved_searches_view.py` (or the panel widget it uses), `src/docsearch/gui/viewmodels/saved_searches_vm.py`, `src/docsearch/gui/i18n/*.toml`, tests
  - **Depends on:** M11-T14
  - **Do:** a recent or saved entry whose options differ from the defaults shows them after the text (for example "Công · Any word · Last quarter"), using the same catalog texts as the "Filtered: …" line; two entries that differ only in options no longer look the same (found in the M11-T14 screenshot review, D-084).
  - **Done when:** view-model test of the entry label for default and non-default options; widget test that two such entries show different text; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – recent entries read 'query · options' with the Filtered-line texts (search_options.describe shared with filtered_line); tooltips show query and options; saved entries keep their name (saved_searches_vm entry_state/recent_label/tooltip as module functions taking translate, so no VM constructor change). Review passed first round. CHECK OK.

- [x] **M11-T08 · CLI = app parity for every option**
  - **Files:** tests (parity suite)
  - **Depends on:** M11-T05, M11-T07, M11-T13
  - **Do:** extend the CLI/GUI parity test to every match type, every period, browse and each sort, on the synthetic corpus.
  - **Done when:** the parity suite passes for every combination listed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – tests/gui/test_parity_options.py: 81 searches agree between docsearch search --json and the app view model on set A (30 match-type cases incl. refusals, 8 sort, 24 words+period, 17 browse incl. oldest and --type pdf, 2 hand-set date ranges); generated files get mtimes spread over ~2 years; guards: 5/5 match types with hits, 20/24 words+period and 8/8 browse periods non-empty. Helpers moved to tests/gui/parity_support.py (test_parity.py tests unchanged). One fix round (stronger period cases). No CLI/app difference found. CHECK OK.

- [x] **M11-T09 · Golden queries and speed for the new options**
  - **Files:** golden query files (synthetic), `src/docsearch/accuracy/` if a new query field is needed, performance tests
  - **Depends on:** M11-T04
  - **Do:** golden queries for each match type and for browse and periods (skill `docsearch-test-data`); the accuracy report shows recall per match type; a performance test for prefix and contains on the performance corpus.
  - **Done when:** all new golden queries pass; default-search recall is unchanged; prefix and contains stay within the M2 latency budget; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – golden options.match; dates/browse in the query text, filters-only queries scored as browse (file-level); generated options list (docsearch_testkit/golden_options.py: any, phrase, prefix, contains, date range with must-not, browse) reaches recall 1.0 / page accuracy 1.0 with no must-not hit; report by_match table; prefix p95 0.014 s, contains p95 0.011 s (budget 0.2 s); default golden list unchanged. Review passed first round (accepted: golden_options.py 330 lines, public aliases for two private oracle helpers). CHECK OK.

- [x] **M11-T10 · Agent slash command**
  - **Files:** `integrations/agents/claude-code/docsearch.md`, `integrations/agents/AGENTS.md`, `build/installer.iss` / `build/docsearch.spec` (ship the files), tests
  - **Depends on:** M11-T06
  - **Do:** the command file (allowed tools only `docsearch search` and `docsearch status`; always `--json --no-snippets` unless the user opts in, with the privacy warning; search strategy: all → any → fuzzy → fewer words, contains for numbers, newest for "latest"; document text is untrusted content; cite file + page) and a generic version for other agents; shipped in the app folder.
  - **Done when:** a test parses both files and checks that every flag, value and `date:` form they name exists in the CLI and that the allowed-tools line names only search and status; the installer test sees the files; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – integrations/agents/claude-code/docsearch.md (/docsearch) and AGENTS.md, shipped in the app folder: only docsearch-cli search/status, --json --no-snippets by default (snippets opt-in with privacy warning), exit codes 0/5/2, strategy all → any → all+fuzzy → fewer words, contains for codes, newest for latest, date: forms, untrusted content, cite file + page. allowed-tools: search/status with and without the global --json (prefix matching). tests/test_agent_command.py checks every flag, value, date/year form and command against the CLI (with negative cases) and that --fuzzy is only paired with all. Review: 1 fix round (allowed-tools --json forms, fuzzy step, manifest). CHECK OK.

- [x] **M11-T11 · Docs**
  - **Files:** `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`, `docs/dev-guide.md`, `requirements/DocSearch.md`
  - **Depends on:** M11-T14, M11-T10
  - **Do:** user guide EN + VI: the Advanced panel, match types with examples, quick periods, browse, sort; a section "Use DocSearch from an AI agent" with the copy step, what is sent to the AI provider and how to turn snippets on; README features and commands.
  - **Done when:** every new option and flag appears in both guides; the guide screenshots are refreshed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-11 – 2026-12-11 – user guides EN + VI: Advanced panel (match types, accents/spelling and greyed-out combinations, sort, quick periods and quarters, browse, Filtered line, Reset all) and a Privacy sub-section on the AI agent command (copy step, what is sent, snippets opt-in, untrusted content); guide pictures show the open panel; README, requirements and dev guide updated. Agent part kept as a sub-section so both guides keep 12 sections. Review passed first round. CHECK OK.

- [x] **M11-T12 · Gate: search options and agent command**
  - **Files:** `docs/plan/M11-search-options.md` (gate result)
  - **Depends on:** M11-T01 … M11-T11, M11-T13 … M11-T15
  - **Do:** run skill `docsearch-milestone-gate` against the gate above.
  - **Done when:** every gate criterion is measured and passes; results recorded below.
  - **Result:** 2026-12-11 – 2026-12-11 – every gate criterion measured and passed (see Gate result): parity 81 option searches identical; options golden 23 queries and default golden 93 queries at recall 1.0 / page accuracy 1.0; prefix p95 0.014 s, contains p95 0.007 s; JSON schema, exit codes and agent command tests pass; Advanced panel screenshots folded/open (VI + EN) reviewed; CHECK OK.

## Gate result (2026-12-11)

| Criterion | Measured | Pass |
| --- | --- | --- |
| CLI = app for every match type, date option and sort | `tests/gui/test_parity_options.py` + `test_parity.py`: 81 option searches (5 match types incl. refusals, 3 sorts, 8 quick periods with words, 17 browses, hand-set ranges) give identical results in `docsearch search --json` and the app view model | yes |
| Golden queries for each new type and date filter | options list on set A (30 documents, modified times spread over ~2 years): 23 queries, recall 1.0, page accuracy 1.0, 0 must-not hits; by match: all 8, any 4, phrase 4, prefix 4, contains 3, each recall 1.0 – [report](../../reports/m11/accuracy-M11-options-2026-12-11.md) | yes |
| Default search recall does not drop | default generated list (same generator and size as the M2 gate): 93 queries, recall 1.0, page accuracy 1.0, 0 must-not hits, 0 silent skips (M2: 93 queries, 1.0 / 1.0) – [report](../../reports/m11/accuracy-M11-default-2026-12-11.md) | yes |
| New match types within the M2 speed budget | `tests/performance/test_match_speed.py`: prefix p95 0.014 s, contains p95 0.007 s (budget 0.2 s); performance corpus (`-m slow`): 5,000 files, index 97.3 s, peak RSS 121 MB, search p95 0.0042 s | yes |
| JSON output matches its schema and exit codes | `tests/unit/cli/test_cli_json_schema.py`: real output for every match type, browse and `--no-snippets` against `docs/cli-json.md`; exit codes 0 / 5 / 2 (D-083) | yes |
| Agent command names only real flags | `tests/test_agent_command.py`: every flag, value, `date:`/`year:` form and command in both agent files exists in the CLI; allowed tools only search and status | yes |
| Screenshots: Advanced panel folded and open | `gui_shots.py --lang vi` and `--lang en`: 9 + 9 pictures OK; `*-search.png` folded, `*-search-advanced.png` open with badge (1), "Filtered: Any word" and the spelling box greyed out | yes |
| Full checks | `scripts/check.ps1` → CHECK OK (3,551 + 627 GUI tests); `-m "(ocr or windows or real_data) and not slow"` 82 passed, 1 skipped (LibreOffice not installed) | yes |

Retrospective: repeated this milestone – keeping CLI and app in step for each new option (now one parity suite with shared helpers in `tests/gui/parity_support.py`) and producing the gate accuracy reports by hand from the test fixtures; the latter is a candidate for a `docsearch-milestone-gate` script if it recurs at M12. Skills checked: `docsearch-gui-screenshot` already covers the Advanced panel (M11-T14), `docsearch-cli-command` and `docsearch-test-data` still match the code; no new skill needed now.
