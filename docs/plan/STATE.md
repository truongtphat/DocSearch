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
- **Base commit for current task:** b0fc6a4
- **Last good commit:** b0fc6a4
- **Last committed task:** M15-T27
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** 13,284 tests + 1 fixed: one full run (1179s) with 2 failed parts, a screenshot script calling a changed function; fixed, both parts and all tests of that skill passed again (M15-T27, 2026-12-24)
- **Open review items:** After M15-T11: let a person add a value DocSearch did not read. M15-T05 real files, counts only (32 files, first 2 pages): dates in 32, amounts in 10, tax codes in 15, exactly two parties in 14, one in 9, three or more in 3, none in 6 (at least 5 look like blank forms). Note for M15-T16: type and finder rules were adjusted after seeing real-file counts, so say so in the report. Later milestone: larger ⋯ mark on buttons; page previews (Search and Contracts) show a horizontal scroll bar they do not seem to need; real M13 fixture for the compatibility test. The task that changes invoices_vm.py for PDF invoices should share the paging and export code with contracts_vm.py. Invoice reader on held-out layouts: 8 of 16 recognised, recall 0.16 (text) and 0.12 (scans); owner asked on 2026-12-24 whether to add a task for wider invoice layouts before the gate
- **Waiting on owner:** contract check sheet reports/real/contract-check.xlsx, 15 real contracts (M15-T16); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19)
- **Next action:** write the brief of M15-T28 (one invoice list, checks, no double count; docs/plan/briefs/M15/M15-T28.md), then dispatch it

## Recent history (last 5, newest first)

- 2026-12-24 – M15-T27 closed: invoices without XML are read by the background pass; no fix round, small fixes by the orchestrator; list split off to M15-T28
- 2026-12-24 – M15-T13 closed: invoice reader; 3 fix rounds and a last fix by the orchestrator (names never sure when other words may follow); CHECK OK: 13254 tests, 808s
- 2026-12-24 – M15-T19 closed: synthetic invoice layouts; 1 fix round (tuning wording too uniform); CHECK OK: 8786 tests, 728s
- 2026-12-24 – M15-T12 closed: OCR confidence on word boxes, layout helper; 1 fix round (two rules missing in the brief); CHECK OK: 8712 tests, 1028s
- 2026-12-24 – M15-T26 closed: page pane beside the contract; 1 fix round; full check OK (8667 tests), real OCR responsiveness test OK alone. Seen once by the implementer, not reproduced in 3 repeats: test_preview_sharpness '_page' AttributeError (property since replaced by a plain attribute)
