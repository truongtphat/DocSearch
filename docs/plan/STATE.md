# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-16
- **Milestone:** M13 – E-invoice data and the Invoices view
- **Current task:** M13-T06
- **Stage:** closing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M12 (tag M12-done, 2026-12-16)
- **Fix round:** 1
- **Base commit for current task:** 528c7b8
- **Last good commit:** 528c7b8
- **Last committed task:** M13-T06
- **Uncommitted work expected:** M13-T06 implementation
- **Progress file:** docs/plan/progress/M13-T06.md
- **Last check (`scripts/check.ps1`):** CHECK OK (M13-T06 review, 2026-12-16)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10)
- **Next action:** commit M13-T06 (commit_tool.py task M13-T06) – held: unrelated worker-fix files in the tree (build/entry_*.py, jobs/workers.py, 2 tests), owner asked

## Recent history (last 5, newest first)

- 2026-12-16 – M13-T06 index e-invoices (1 fix round: survey counts XML; reviewer pinned 28/4 split)
- 2026-12-16 – check.ps1 hung once in pytest (~2 h, child processes would not stop); rerun with faulthandler_timeout passed in 7 min – watch for an intermittent subprocess hang
- 2026-12-16 – M13-T04 invoice checks + number words (review passed first round) → D-098
- 2026-12-16 – M13-T05 invoice tables (1 fix round: tax codes verbatim + key column; CHECK OK)
- 2026-12-16 – M13-T03 safe XML reader (review passed first round; fuzz found bad_encoding; CHECK OK)
