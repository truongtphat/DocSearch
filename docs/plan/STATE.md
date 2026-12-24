# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-24
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** none
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 0
- **Base commit for current task:** cef2c4d
- **Last good commit:** cef2c4d
- **Last committed task:** M15-T25
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** 8522 tests: all parts OK except pytest gui 15/28, a 300 s time limit in the screenshot end-to-end test on a busy PC; that part run again alone on the same code: OK, 200 s (M15-T25, 2026-12-24)
- **Open review items:** After M15-T11: let a person add a value DocSearch did not read. M15-T05 real files, counts only (32 files, first 2 pages): dates in 32, amounts in 10, tax codes in 15, exactly two parties in 14, one in 9, three or more in 3, none in 6 (at least 5 look like blank forms). Note for M15-T16: type and finder rules were adjusted after seeing real-file counts, so say so in the report. Later milestone: larger ⋯ mark on buttons; real M13 fixture for the compatibility test. The task that changes invoices_vm.py for PDF invoices should share the paging and export code with contracts_vm.py
- **Waiting on owner:** contract check sheet reports/real/contract-check.xlsx, 15 real contracts (M15-T16); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19)
- **Next action:** split M15-T24 into the service (T24) and the page pane (T26), brief and run M15-T24

## Recent history (last 5, newest first)

- 2026-12-24 – 2026-12-24 – M15-T25 done: tax code no longer joined with the next line
- 2026-12-24 – 2026-12-24 – M15-T23 done: contracts page
- 2026-12-24 – M15-T11 done: contracts view models
- 2026-12-24 – M15-T22 done: copies of a contract count once
- 2026-12-24 – M15-T10 done: confirm, correct, reject and undo read values
