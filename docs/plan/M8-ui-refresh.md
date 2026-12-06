# M8 – UI refresh

**Goal:** a calmer, modern desktop app in a dashboard style: a top bar with tabs, a light grey page with white rounded cards, soft colours, and a new **Overview** tab that shows at a glance how much is indexed and what still needs attention. Search stays the main task and keeps every feature it has. Owner request (D-064); the look is DocSearch's own (D-065). Results are grouped by file in the app and the CLI (D-066). Word files are previewed with their original layout (D-067). Staff get a step-by-step user guide in Vietnamese and English.
**Gate:** every screen uses the theme (no colour or font literal outside `gui/theme/`); the Overview numbers equal `docsearch status` on the same index; the search window still gives the same results as the CLI on the golden list, grouped and ungrouped and stays responsive during OCR (M5 tests pass); a synthetic `.docx` previews as a layout page with highlights (Word present) and as text when Word is missing; offscreen screenshots of every tab on a synthetic index reviewed; the user guide (VI + EN) covers every tab and is linked from the README and the app; `scripts/check.ps1` passes.
**Status:** Done (2026-12-07)

## Design (D-065)

```
┌ DocSearch   [Tổng quan] [Tìm kiếm] [Hoạt động]          ⚙  VI/EN ┐  top bar (white)
│                                                                   │
│ ┌ purple ─┐ ┌ blue ───┐ ┌ green ──┐ ┌ orange ─┐                   │  Overview:
│ │ Files   │ │ Pages   │ │ OCR wait│ │ Problems│   gradient tiles  │  4 number tiles
│ └─────────┘ └─────────┘ └─────────┘ └─────────┘                   │
│ ┌ Files by type ──────────┐ ┌ Files by state ─────────┐           │  2 donut cards
│ │ (donut)  legend + count │ │ (donut)  legend + count │           │
│ └─────────────────────────┘ └─────────────────────────┘           │
│ ┌ Problems by reason (bars) ──────────────────────────┐           │  1 bar card
└───────────────────────────────────────────────────────────────────┘  page: light grey
```

- Page `#F4F6FA`, cards white with 8 px radius and a 1 px `#E4E8F0` border, 16 px gaps, Segoe UI (Vietnamese-safe), body 10 pt, card titles 11 pt semibold.
- Accents (tiles, charts): purple `#7B6CF6`→`#A08CFF`, blue `#1EA7F2`→`#38C7F5`, green `#22B573`→`#5FD08F`, orange `#F59E2B`→`#F7C35A`; text `#1F2937`, muted `#6B7280`, primary button `#1E88E5`.
- Tabs: Overview, Search, Activity (activity runs + problems). Settings and language move from the menu bar into the top bar (gear button, language button). Saved searches become a left panel inside the Search tab (no dock).
- Search tab: a search card (box + Search button, filters in one tidy row of compact controls), then results and preview side by side as two cards. Result rows: file-type badge (PDF / Word / Excel), file name in bold, folder and page muted, snippet with highlight.
- Charts are painted with `QPainter` (no QtCharts: smaller installer). Colours come from the theme only.

## Tasks

- [x] **M8-T01 · Theme tokens and stylesheet**
  - **Files:** `src/docsearch/gui/theme/{__init__,tokens,stylesheet}.py`, `src/docsearch/gui/app.py`, `tests/gui/test_theme.py`
  - **Depends on:** M7-T02
  - **Do:** frozen dataclass of design tokens (colours, radii, spacing, fonts) as in the design above; `build_stylesheet(tokens) -> str` (QSS for QMainWindow, cards via object name/property `card`, buttons, line edits, combo boxes, check boxes, list views, tabs, status bar, scroll bars); `apply_theme(app)` sets font + stylesheet; called in `main` and `run_smoke`. Move the existing colours into tokens: tray icon states (`gui/icons.py`), result tag/folder colours (`widgets/result_list.py`), preview highlight (`widgets/preview.py`). A test fails when a colour literal (`#rrggbb`, `QColor(` with numbers) appears under `gui/` outside `gui/theme/`.
  - **Done when:** theme applied in app and smoke; QSS parses (no Qt warning); literal-colour test passes.
  - **Result:** 2026-12-05 – `gui.theme` package: frozen `Tokens` (D-065 palette, gradients, chart, tray, highlight, sizes, font), `build_stylesheet` (Qt-free QSS: page, cards via `card` property, labels, buttons incl. `primary`, fields, views, tabs, status bar, thin scroll bars), `apply_theme` in `main`/`run_smoke`; tray, result list and preview colours moved into tokens (folder grey now `muted`); test bans colour literals under `gui/` outside `gui/theme/`. Check boxes keep the native style (not in brief) – later tasks may add a rule.

- [x] **M8-T02 · Index breakdown for the Overview**
  - **Files:** `src/docsearch/index/status_queries.py`, `src/docsearch/domain/status.py`, `src/docsearch/services/status.py`, `src/docsearch/cli/commands/status_cmd.py`, tests
  - **Depends on:** M7-T02
  - **Do:** `StatusReport` gains `files_by_kind` (indexed, non-failed files per `FileKind`, every kind present) and `pages` (stored pages/sections/sheets); SQL in `index/status_queries.py`; `StatusService.snapshot()` fills them. `docsearch status` prints a "Type / Files" table and the page count, and `--json` carries both, so CLI and GUI show the same numbers.
  - **Done when:** query, service and CLI tests (table + JSON); `pages` equals `SearchService` corpus pages on the same index.
  - **Result:** 2026-12-05 – `StatusReport.files_by_kind` (non-failed files per `FileKind`, every kind filled with 0; unknown kind strings → `unknown`) and `pages` (rows in `pages`, equals `corpus_counts().pages`); SQL in `index/status_queries.py`; `docsearch status` prints a Type / Files table (`unknown` row only when non-zero) and `Pages stored`; `--json` has `files_by_kind` and `pages` (empty/0 without an index).

- [x] **M8-T03 · Chart and tile widgets**
  - **Files:** `src/docsearch/gui/widgets/{stat_tile,donut_chart,bar_chart,card}.py`, `tests/gui/test_chart_widgets.py`
  - **Depends on:** M8-T01
  - **Do:** `Card` (white frame with title), `StatTile` (gradient tile: label, big number, small caption), `DonutChart` (segments + centre total + legend with counts), `BarChart` (horizontal bars with labels and values). Painted with `QPainter`, colours from tokens, data passed as tuples of (label, value); empty data draws an empty state; numbers formatted with the catalog's thousands separator.
  - **Done when:** offscreen render tests (non-blank, correct segment angles from data, empty state); no colour literal outside theme.
  - **Result:** 2026-12-05 – `gui/widgets/`: `Card` (frame with `card` property, title label role), `StatTile` (gradient tile, clickable), `DonutChart` (+ legend, pure `slice_spans` helper), `BarChart` (pure `bar_lengths` helper); colours from tokens; `format_count` thousands separator; empty states (grey ring / caller text). Zero-total `slice_spans` returns one zero span per value so legend rows align.

- [x] **M8-T04 · App shell: top bar and tabs**
  - **Files:** `src/docsearch/gui/views/{top_bar,search_page,activity_page}.py`, `src/docsearch/gui/views/main_window.py`, `src/docsearch/gui/views/{result_actions_view,saved_searches_view}.py`, `src/docsearch/gui/tray.py`, `src/docsearch/gui/app.py`, `src/docsearch/gui/views/settings.py`, `src/docsearch/gui/widgets/language_menu.py`, i18n, tests
  - **Depends on:** M8-T01
  - **Do:** move the search UI unchanged into `SearchPage`; top bar (app name, tab buttons Overview / Search / Activity, settings gear, language button) over a `QStackedWidget`; saved searches and export leave the dock/toolbars. Search is the default tab and keeps focus in the search box. Menu bar and toolbar removed; their actions (settings, language, export) are reachable from the top bar / search tab. Ctrl+Alt+F hotkey and tray still bring up the Search tab. Activity window content becomes the Activity tab (runs + problems).
  - **Done when:** tab switching tests; every former menu action still reachable (test); tray/hotkey tests pass; M5 responsiveness tests pass.
  - **Result:** 2026-12-05 – `TopBar` (app name, tab buttons, settings, language) over a `QStackedWidget`; `SearchPage` (+ `FilterBar` split out to stay < 300 lines), `ActivityPage` replaces `widgets/activity_window.py`; menu bar and toolbar gone, export/save are search-page buttons; `MainWindow.add_page(..., first=True)` ready for the Overview; tray takes a `TrayWindow` protocol and shows the Search tab. Catalog key `saved.title` is now unused (dock gone). The slow+ocr scenario `test_scenario_b_real_ocr_run_never_stalls_the_window` times out on this machine (66–67 of 76 pages in 60 s) on this commit and on the base commit, so the cause is machine timing; recheck at the gate.

- [x] **M8-T05 · Search tab as cards**
  - **Files:** `src/docsearch/gui/views/search_page.py`, `src/docsearch/gui/views/preview_split.py`, `src/docsearch/gui/widgets/result_list.py`, tests
  - **Depends on:** M8-T03, M8-T04
  - **Do:** search card (box + Search button + compact filter row), results card and preview card side by side, saved searches as a collapsible left panel (no dock); result rows with a file-type badge, bold file name, muted folder/page, highlighted snippet (delegate paints with tokens). Behaviour unchanged (Enter searches, D-062).
  - **Done when:** existing search/preview/action/saved-search tests pass (updated only for widget lookup); 10k results still scroll smoothly; parity test passes.
  - **Result:** 2026-12-05 – search card (box, primary Search button, `FilterBar`), cards row via `split_cards` (saved 220 px collapsible / results / preview, stretch 0/2/3); result rows 72 px with file-type badge (new `badge_*` tokens, `kind.badge_*` keys), bold name + OCR tag, muted folder · unit, elided snippet with bold matches, selection fill + 3 px primary bar. The result count is in the results card title; the incomplete-index banner sits under the search card. Responsiveness OCR scenario passed on rerun (timing-sensitive, see M8-T04).

- [x] **M8-T06 · Overview tab**
  - **Files:** `src/docsearch/gui/viewmodels/overview_vm.py`, `src/docsearch/gui/views/overview_page.py`, `src/docsearch/gui/container.py`, i18n, tests
  - **Depends on:** M8-T02, M8-T03, M8-T04
  - **Do:** view model maps the status report the shell already polls each second (no extra index reads), recomputed only while the tab is visible; page shows 4 tiles (files indexed, pages, pages waiting for OCR, problems), donut "files by type", donut "files by state", bars "problems by reason" (plain-language reasons from the catalog). Clicking the Problems tile opens the Activity tab. Empty index → friendly empty state pointing to Settings.
  - **Done when:** view-model tests with a fake service; numbers equal `docsearch status` on a synthetic index; no refresh while hidden.
  - **Result:** 2026-12-05 – `OverviewViewModel` (pure `overview_of(report)`: files, pages, OCR waiting/paused, problems, by kind (DOC+DOCX = Word), by state, top 6 reasons + more) recomputed from the shell's reads only while visible; `OverviewPage` (4 tiles, 2 donuts, bar chart, empty state with Settings) added first in the top bar, Search stays the start tab; problems tile opens Activity. Parity test against `docsearch status --json`. New catalog keys `kind.xlsx`, `kind.unknown`.

- [x] **M8-T07 · Dialogs in the new style**
  - **Files:** `src/docsearch/gui/views/{settings,wizard}.py`, `src/docsearch/gui/widgets/{activity_window,problem_list,status_bar}.py`, `src/docsearch/gui/views/summary_banner.py`, tests
  - **Depends on:** M8-T04
  - **Do:** settings, first-run wizard, problem list, status bar and summary banner use cards / theme properties instead of ad hoc styling; primary actions use the primary button style.
  - **Done when:** existing dialog tests pass; literal-colour test passes; screenshots reviewed.
  - **Result:** 2026-12-05 – Settings groups in cards (Folders, Schedule, Other / Scanned files, Other) inside scroll areas, OK primary; wizard pages in one card, Next/Finish primary; Activity Now/Queue/history and problem list in cards, Retry all primary, frameless tables; status line `role=muted`, flat Details; banner `role=notice`; QSS for notice and muted bold table headers. `settings.py` is 375 lines (329 before; split it when it is next touched).

- [x] **M8-T08 · GUI screenshot harness (skill)**
  - **Files:** `.claude/skills/docsearch-gui-screenshot/{SKILL.md,scripts/gui_shots.py,tests/test_gui_shots.py}`, `CLAUDE.md`
  - **Depends on:** M8-T06
  - **Do:** skill + script that builds a synthetic index in a temp folder (testkit generators, no real data), opens the app with that config, renders every tab and dialog with `QWidget.grab()` (Windows platform, window not shown, so fonts render) and writes PNGs to `reports/screens/` (git-ignored). Needs the venv (stated in SKILL.md).
  - **Done when:** script tests pass; PNGs produced for every tab; skill registered in CLAUDE.md and the changelog.
  - **Result:** 2026-12-05 – skill `docsearch-gui-screenshot` (`gui_shots.py`, requires venv): synthetic corpus (testkit) + one in-process indexing pass + queued OCR pages + one corrupt PDF, app rendered with `WA_DontShowOnScreen`, PNGs `<lang>-{overview,search,activity,settings,wizard}.png` in `reports/screens/`; work folder inside the output folder (no user name in paths), removed unless `--keep`; exit 1 on a blank grab. `skill_lint` implements the "requires venv" exemption. Window minimum width is ~1332 px. First review → D-068 / M8-T16.

- [x] **M8-T16 · Visual fixes from the screenshot review**
  - **Files:** `src/docsearch/gui/theme/{__init__,tokens,stylesheet}.py`, `src/docsearch/gui/views/{settings,overview_page,search_page}.py`, `src/docsearch/gui/views/wizard.py`, `tests/gui/test_theme.py`, `tests/gui/test_dialog_look.py`
  - **Depends on:** M8-T08
  - **Do:** (D-068) `apply_theme` sets the Fusion style and a light `QPalette` from tokens; QSS for check-box/radio indicators and for page backgrounds (stacked pages, scroll-area viewports); no black frame on the saved-searches list; preview empty area uses the page colour; Settings and wizard get a minimum size from tokens so no field is cut off.
  - **Done when:** tests for palette roles and dialog minimum width; `gui_shots.py` screenshots (vi and en) show no dark area and no clipped field (orchestrator review).
  - **Result:** 2026-12-06 – `apply_theme` sets Fusion then `build_palette(tokens)` (Window/Base/Text/Button/Highlight/… from tokens, disabled text muted); QSS for check-box/radio indicators and page backgrounds; preview `PageView` background = page; Settings min 560×520, wizard min 640×480 (tokens), no horizontal scroll in settings. Screenshots (vi, en) reviewed: no dark area, boxes visible, no clipping. Test fixtures restore style only when its name changed (re-setting the same style crashed Qt).

- [x] **M8-T17 · Fix order-dependent (flaky) tests**
  - **Files:** `tests/conftest.py`, leaking test modules (fixtures/teardown only), the source file owning a thread that is not joined (if any)
  - **Depends on:** M8-T11
  - **Do:** reproduce the intermittent failures of `test_maintenance::test_delete_removes_index_and_copies` and `test_status_cmd::test_status_without_index_is_friendly_and_exits_zero`; add an autouse guard that fails a test leaving threads/child processes running; fix every leak at its root (no retries, skips or weakened assertions).
  - **Done when:** main pytest suite green 5 runs in a row; gui suite and `check.ps1` pass; guard in place.
  - **Result:** 2026-12-06 – root cause: Qt tests under `tests/gui` without the `gui` marker ran in the main suite; their queued `QThreadPool` work later called `open_default_index()` in other tests' data folders (~2000 opens per run). `tests/gui/conftest.py` marks all of `tests/gui` as `gui`; autouse guard `_no_stray_background_work` in `tests/conftest.py` (threads, child processes, Qt pool; 2 s grace; empty allow-list). No product change needed. Main suite green 5/5 runs, time unchanged (D-069).

- [x] **M8-T09 · Docs and README**
  - **Files:** `docs/architecture.md` §5, `README.md`, `docs/dev-guide.md`, `requirements/DocSearch.md`
  - **Depends on:** M8-T05, M8-T06, M8-T07, M8-T11 … M8-T14
  - **Do:** describe the shell, tabs, theme module, Overview grouped results (D-066) and the Word layout preview with its cache (D-067); README feature list mentions the Overview tab, results grouped by file and the original-layout Word preview; README CLI example shows grouped output (no real-data screenshots).
  - **Done when:** docs match the code.
  - **Result:** 2026-12-06 – architecture (shell, pages, theme, painted charts, grouped search, data folder incl. preview-cache/), README (Overview, grouped results, Word layout preview bullets; grouped CLI example with fictional names), dev-guide 'Desktop app look', requirements (tabs, Overview = status). Review: orchestrator made the CLI example its own README section and used the real en dash.

- [x] **M8-T11 · Search results grouped by file (service + CLI)**
  - **Files:** `src/docsearch/domain/models.py`, `src/docsearch/search/{engine,file_groups}.py`, `src/docsearch/index/` match store (file-level count/fetch), `src/docsearch/services/search.py`, `src/docsearch/cli/commands/search_cmd.py`, `src/docsearch/services/opening.py` (only if `remember` needs groups), tests
  - **Depends on:** M7-T02
  - **Do:** D-066. `FileGroup` (frozen: file path, kind, `needs_ocr`, `hit_count`, `units` in order, `hits` ≤ `MAX_HITS_PER_FILE`=20 in unit order) and `FileSearchResult` (groups, `total_files`, `total_hits`, page, page_size, elapsed). Engine counts and pages matching **files** in SQL (rank = best hit: exact tier before fuzzy, then BM25), then fetches the best units of the files on the page only. `SearchService.search_files(...)` mirrors `search()` arguments; `search()` unchanged (accuracy, export keep it). CLI groups by default: `Found 9 files (23 pages) in …`, one numbered entry per file with `pages 25, 27` and an indented snippet per hit; `--no-group` = old output; `docsearch open N` opens file N at its best unit; `--json` carries `files` when grouped.
  - **Done when:** engine tests (ranking, paging over files, fuzzy tier, cap of 20, `hit_count`/`units` exact), service test on a synthetic index (every page hit of `search()` appears in exactly one group), CLI table/JSON/`--no-group`/`open N` tests; memory bounded by page size.
  - **Result:** 2026-12-06 – `SearchService.search_files` → `FileGroup`s (file, best hit, up to 20 hits, unit numbers, hit count), paged over files; `search/file_groups.py` (`run_file_search`: exact-tier files by best bm25 rank in SQL, then fuzzy-only files; fuzzy pages of exact files join their group); new store methods in `index/search_queries.py` (`WITH … AS MATERIALIZED` needed for bm25 under an aggregate); CLI grouped by default (`--group/--no-group`, JSON one entry per file, `open N` = best unit of file N); printing split into `search_print.py`. Existing per-page CLI tests pass `--no-group`. Review: `engine._fuzzy_ids` made public as `fuzzy_page_ids` (orchestrator). `domain/models.py` is 372 lines (318 before).

- [x] **M8-T12 · Grouped result list in the Search tab**
  - **Files:** `src/docsearch/gui/viewmodels/{search_vm,result_model}.py`, `src/docsearch/gui/widgets/result_list.py`, `src/docsearch/gui/views/search_page.py`, i18n, tests
  - **Depends on:** M8-T05, M8-T11
  - **Do:** D-066. The list pages over files from `search_files` (lazy, 100 files per page); a file row shows badge, bold name, muted folder · "2 matches · pages 25, 27", best snippet, and an expand arrow; expanding inserts one sub-row per hit (unit + snippet), clicking a sub-row previews that unit; a file row previews its best unit. "Group by file" check box in the filter row (on by default, remembered in settings) switches to the per-page list. Open / Show in folder / searchable copy act on the selected file (sub-row: its page).
  - **Done when:** view-model tests (expand/collapse row mapping, lazy paging, toggle); parity test grouped and ungrouped; 10k-file list scrolls smoothly; no colour literal outside theme.
  - **Result:** 2026-12-06 – grouped list by default (`group_by_file` setting, remembered via `group_preference_saver`): file rows (badge, name, n matches, folder · units, best snippet, arrow) expand to sub-rows (one per kept hit, 40 px, indented) that preview/open their unit; `grouped_rows.py` row mapping, `ResultListView` (arrow click, Right/Left/Enter), painters split into `result_delegate.py` / `grouped_delegate.py` / `row_paint.py`; flat mode unchanged. Grouped summary "N files, M pages". Fix round 1: filter row on two lines, window min width 1206/1232 px (vi/en, test ≤ 1280); `result_list.py` 464 → 197 lines. Folder label clipped at 160 px (tooltip has the full path).

- [x] **M8-T13 · Word PDF rendering and preview cache**
  - **Files:** `src/docsearch/platform/word_com.py`, `src/docsearch/services/preview_cache.py`, `src/docsearch/services/indexing_events.py` (invalidate hook), `src/docsearch/services/container.py`, tests
  - **Depends on:** M7-T02
  - **Do:** D-067. `WordConverter.convert_to_pdf(source, target)` (same script with the save format as a parameter: 16 docx, 17 PDF; read-only, macros off, orphan control unchanged). `PreviewCache` under `<data>/preview-cache`: `get(path) -> Path | None` (valid only if sidecar size + mtime_ns match the file), `put(path, render: Callable[[Path], None]) -> Path` (temp + atomic rename, sidecar written last), `forget(path)`, LRU eviction to 500 MB by last use; names are SHA-256 of the normalized path. The indexer's `EventHandler` calls `forget` for changed, moved and deleted files (optional dependency, no-op when absent).
  - **Done when:** unit tests with a fake runner (PDF argv, password/timeout errors), cache tests (hit, stale size/mtime → miss and old files removed, forget, eviction order, atomic write leaves no partial file, no file name in cache paths), indexer test that a changed/deleted file is forgotten; a `windows`-marked test converts a synthetic `.docx` with real Word when present (skips otherwise).
  - **Result:** 2026-12-06 – `WordConverter.convert_to_pdf` (shared `_convert`, `SaveAs2(..., 17)`, read-only, macros off); `services/preview_cache.py` `PreviewCache` (SHA-256 path key, PDF + size/mtime sidecar, atomic tmp+replace, LRU 500 MB, stray tmp cleanup, long-path stat); `IndexingService(preview=...)` forgets changed/moved/deleted files (failures logged). Real-Word test in `tests/windows`. Review: orchestrator made the eviction scan skip files deleted between listing and stat (indexer process race); real Word verified rendering to the cache's tmp name.

- [x] **M8-T14 · Original-layout preview for Word files**
  - **Files:** `src/docsearch/services/preview.py` (split `services/preview_layout.py`), `src/docsearch/services/container.py`, `src/docsearch/gui/viewmodels/preview_vm.py`, `src/docsearch/gui/widgets/preview.py`, i18n, tests
  - **Depends on:** M8-T13, M8-T05
  - **Do:** D-067. For `.docx`/`.doc`, `PreviewService.preview` takes the cached PDF (or makes it through `PreviewCache.put` + `WordConverter.convert_to_pdf`) and renders it with the PDF previewer and its word boxes; the section is mapped to the layout page by the n-th occurrence rule; `PagePreview` gains `layout_page`/`layout_page_count` (None for other kinds). `needs_layout(path) -> bool` (cache miss for a Word file) lets the view model show "Preparing original layout…" while the worker runs. Word missing or conversion failure → today's text preview plus note `preview.layout_unavailable`. Next/previous match unchanged (units).
  - **Done when:** service tests with fake converter and fake PDF previewer (hit, miss → one conversion, stale → reconversion, failure → text + note, page mapping incl. not-found → page 1, `.xlsx` unchanged); view-model test of the preparing state; original file bytes and mtime unchanged after preview (test); `windows`-marked end-to-end test with real Word when present.
  - **Result:** 2026-12-06 – Word files (.docx/.doc) previewed as Word's own layout from the M8-T13 cache, section mapped to the layout page by the n-th occurrence rule (pages read lazily), matches highlighted; 'Preparing original layout…' on a cache miss only; Word missing/failing → text preview with a note; Excel unchanged; original untouched (hash+mtime test); real-Word test passes. Review: 1 fix round split preview.py (385 → 298 lines) into preview_words/preview_boxes/preview_result; orchestrator made gui_shots retry removing its work folder (flake under load).

- [x] **M8-T15 · User guide for staff (Vietnamese and English)**
  - **Files:** `docs/user-guide.vi.md`, `docs/user-guide.md`, `docs/img/gui/*.png` (synthetic only, D-055 allowlist), `build/docsearch.spec` (bundle the guides), `README.md`, `src/docsearch/gui/views/top_bar.py` (help link), i18n, tests
  - **Depends on:** M8-T08, M8-T12, M8-T14
  - **Do:** a plain-language guide for finance staff, Vietnamese first and an English twin with the same sections: install and first-run wizard, choosing folders, searching (Enter, filters, exact / spelling-tolerant), results grouped by file, the preview (original layout for Word, highlights, next/previous match, "Preparing original layout…"), open / show in folder / print / copy / export to Excel, saved searches, Overview and Activity tabs, scanned files and "Not fully read yet", tray icon and Ctrl+Alt+F, pausing indexing, common problems and what to do, privacy (offline, originals never changed). Screenshots only from the M8-T08 harness on a synthetic index (fictional names). The top bar gets a "Help" (?) button that opens the guide in the UI language (installed next to the app). README links the guide.
  - **Done when:** both files have the same headings (test); every screenshot link resolves and is under 1 MB; hygiene test passes; help button opens the right language (test with fake opener); guide wording reviewed by the owner.
  - **Result:** 2026-12-06 – VI + EN user guides (same 11 sections, catalog button names, synthetic pictures), Help (?) button shows the guide in an in-app window in the UI language (D-070), guides bundled in the build, README links both. Review: 1 fix round (in-app Help window instead of the default viewer; guide naming moved to gui/). Owner approved the Vietnamese wording 2026-12-06.

- [x] **M8-T18 · OCR pass: no re-queue of a result still on its way**
  - **Files:** `src/docsearch/services/ocr_pass.py`, tests in `tests/unit/` (+ `tests/performance/test_ocr_memory.py` must pass)
  - **Depends on:** –
  - **Do:** found at the M8 gate (`test_two_ocr_workers_stay_under_the_memory_budget`: 13 pages stored for 12 jobs, every run). A worker marks its job `done` before its result reaches the parent; when the queue looks drained, `_collect` calls `reconcile_lost` at once, re-queues that job (D-040) and the page is OCR'd twice (upsert keeps the DB right; the work and the count are wrong). Before reconciling, keep taking results for a short grace period until none arrive; only then re-queue the jobs still without a page.
  - **Done when:** unit test with a fake pool whose last result arrives after the queue shows drained → stored once, no re-queue, `pages_stored == jobs`; a truly lost result is still re-queued (existing D-040 tests pass); the memory test passes.
  - **Result:** 2026-12-07 – `_collect` waits until no result has arrived for 2 s (`services/ocr_grace.py` `wait_for_in_flight`, injected sleep) before `reconcile_lost`, only while workers are alive; memory test now stores 12/12 (peak 1396 MB). Tests: result in transit stored once, really lost result still re-queued after the grace, no wait without workers. Note: `ocr_pass.py` is 319 lines (314 before) – split when next touched.

- [x] **M8-T19 · Responsiveness scenario B: check the stall first, timeout from measurements**
  - **Files:** `tests/gui/test_responsive.py`
  - **Depends on:** –
  - **Do:** `test_scenario_b_real_ocr_run_never_stalls_the_window` asserts "OCR finished in 60 s" before the stall limit, so on a slower machine (M5: 76 pages in ~57 s; M6 gate: 41–43 pages per 60 s; M8 gate: 70 of 76) it fails before measuring the criterion (window stall < 100 ms). Assert progress and the stall limit first; give the full OCR a window sized from these numbers with a comment, and print the measured pages per second.
  - **Done when:** the scenario passes on this machine with the stall measured and printed.
  - **Result:** 2026-12-07 – OCR window 150 s with the measured history in a comment, pages/s printed; scenario B: 76/76 pages in 65.1 s (1.17 pages/s), max stall 1.6 ms (limit 100). Done by the orchestrator.

- [x] **M8-T20 · A code that contains a number is searched only as itself (D-071)**
  - **Files:** `src/docsearch/text/finance.py`, `src/docsearch/search/query.py`, `src/docsearch/text/snippet.py` (docstring), tests `tests/unit/text/test_finance.py`, `tests/unit/search/test_query.py`, `tests/unit/text/test_snippet.py`, `tests/unit/test_preview_service.py`
  - **Depends on:** –
  - **Do:** made outside the plan during the M8 gate and adopted by the owner: `FinanceTokenizer.word_tokens` gives a query word its finance tokens only when they cover the whole word, so `HĐ.01.XY1234567890…` no longer becomes `… OR 01`. Test data made fictional (a code that looked real, and a tax code that passed the checksum).
  - **Done when:** unit tests for whole-word vs fragment expansion; index tokens unchanged; hygiene test passes; full checks pass.
  - **Result:** 2026-12-07 – `FinanceTokenizer.word_tokens` + query parser (D-071), made outside the plan during the gate and adopted by the owner; orchestrator review replaced a real-looking contract code and a checksum-valid tax code in test data (also in two older tests) with fictional ones. CHECK OK.

- [x] **M8-T10 · Gate: UI refresh**
  - **Files:** `docs/plan/M8-ui-refresh.md`, `docs/plan/README.md`, `README.md`
  - **Depends on:** M8-T01 … M8-T09, M8-T11 … M8-T20
  - **Do:** skill `docsearch-milestone-gate`: full `scripts/check.ps1` (gui suite included); Overview vs `docsearch status` on the synthetic index; golden-list parity (grouped and ungrouped); responsiveness tests; screenshot review of every tab; retrospective and skill check.
  - **Done when:** gate table filled and passed.
  - **Result:** 2026-12-07 – gate passed (table above): screens vi/en/dark/1280 reviewed, Overview = status, parity grouped/flat, Word layout cached 0.15 s, 3 clean check runs, slow suites pass after M8-T18/T19; M8-T20 adopted. Screenshot harness extended (preview screens, --dark).

## Gate result (2026-12-06)

| Criterion | Measured | Pass |
| --- | --- | --- |
| Every screen themed | `test_no_colour_literals_outside_theme` passes; `gui_shots.py` screens (overview, search, activity, settings, wizard, search + PDF preview, search + Word preview) reviewed in vi and en | yes |
| Overview numbers equal `docsearch status` | parity test passes; screenshot index: 16 files (PDF 10 · Word 3 · Excel 3), 45 pages, 3 pages waiting for OCR, 1 problem (fake extension), 15 complete + 1 not fully read – same in the Overview and in `docsearch status` | yes |
| Same results as the CLI (grouped and flat, D-066) | `tests/gui/test_parity.py` passes in both modes | yes |
| User guide | VI + EN guides, same 11 sections (test), linked from README and the Help (?) button (in-app window, D-070); owner approved the Vietnamese wording | yes |
| Word layout preview (D-067) | `windows` tests of M8-T13/T14 pass with Word; text-fallback and original-unchanged (hash + mtime) tests pass; Word preview screenshot shows the layout page ("Trang 1/1") with highlights | yes |
| Responsive during OCR | `tests/gui/test_responsive.py` passes | yes |
| 10k results scroll smoothly | `tests/gui/test_result_list_scroll.py` passes | yes |
| Full checks | `scripts/check.ps1` → CHECK OK (final run with M8-T18 … T20: main 2642 passed, gui 502 passed) | yes |
| Preview pane seen | harness extended (gate helper): `<lang>-search-preview-pdf.png` and `-word.png`; reviewed vi and en | yes |
| Windows dark mode (D-068) | `gui_shots.py --dark` forces Qt's dark colour scheme (stands in for Windows dark mode); all 7 screens identical light theme, no dark area | yes |
| Word layout preview speed (D-067) | generated 45-page `.docx`, match on page 40: first preview 5.67 s (Word converts), cached 0.15 s / 0.14 s; mapped to layout page 40/45 with 1 highlight | yes (< 1 s cached) |
| Window fits 1280 px | `test_main_window_fits_a_1280_px_screen_with_the_theme` passes; `gui_shots.py --size 1280x720` reviewed, nothing clipped | yes |
| Former flakes (D-069) | `scripts/check.ps1` passed 3 runs in a row (main 2623 passed each run); first `-m "slow or ocr or windows"` run: 2 failures → fix tasks M8-T18 (OCR result re-queued while still on its way) and M8-T19 (scenario B timed out on OCR speed before the stall check); after the fixes 86 passed, 3 skipped (LibreOffice absent; Ctrl+Alt+F taken on this PC); scenario B 76/76 pages in 65.1 s, max stall 1.6 ms; OCR memory 12/12 pages, peak 1396 MB | yes |
| Packaged smoke | `tests/gui/test_smoke_flag.py` passes (in the gui step) | yes |

Added during the gate: M8-T18, M8-T19 (slow-suite failures) and M8-T20 (identifier search fix made outside the plan, adopted by the owner, D-071). Follow-ups (not gate criteria): `services/ocr_pass.py` is 319 lines – split when next touched; English status line says "1 files are not fully read yet" (plural); `gui_shots.py` grew to ~495 lines – split it when it is next extended.

Retrospective: work that repeated this milestone – screenshot review after each UI task (the harness covered it; now also the preview and dark mode) and orchestrator one-line fixes after review. The Word preview timing was a throw-away script; if layout speed must be re-measured at later gates, turn it into a `docsearch-gui-screenshot` or accuracy-harness script then. Skills checked: `docsearch-gui-screenshot` updated (preview screens, `--dark`, cleanup retries); `docsearch-phase` note – `plan_tool.py mark --done` adds the date itself, so the Result text must not start with one.
