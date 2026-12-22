# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-22
- **Milestone:** M14 – Office-first UI refresh
- **Current task:** M14-T21
- **Stage:** closing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M12 (tag M12-done, 2026-12-16)
- **Fix round:** 0
- **Base commit for current task:** 6bb4fed
- **Last good commit:** 6bb4fed
- **Last committed task:** M14-T21
- **Uncommitted work expected:** M14-T21 files
- **Progress file:** docs/plan/progress/M14-T21.md
- **Last check (`scripts/check.ps1`):** all steps OK, 7071 tests (M14-T21, 2026-12-22, parallel_check.py)
- **Open review items:** none; owner asked about the UI mockup: offered a task to remove the Searches column (feature map says a dropdown), no answer yet
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19)
- **Next action:** When parallel_check is OK: mark, commit M14-T21; then ask the owner about the Searches column and power before gate M14-T22

## Recent history (last 5, newest first)

- 2026-12-22 – M14-T21 done: user guides, README, pictures and demo
- 2026-12-22 – M14-T20 done: screenshot review at three scalings and two themes
- 2026-12-22 – M14-T19 done: plain words and the feature-map test
- 2026-12-22 – M14-T25 done: Group by file, Start and Details removed
- 2026-12-22 – M14-T24 done: a removed folder leaves the search results
