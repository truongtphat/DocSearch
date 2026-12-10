# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-10
- **Milestone:** M11 – Search options and agent command
- **Current task:** M11-T01 · Match types in the search engine
- **Stage:** implementing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M8 (tag M8-done, 2026-12-07)
- **Fix round:** 0 / 3
- **Base commit for current task:** PENDING
- **Last good commit:** 376b982
- **Last committed task:** M10-T09
- **Uncommitted work expected:** M11-T01 files (manifest in the progress file)
- **Progress file:** docs/plan/progress/M11-T01.md
- **Last check (`scripts/check.ps1`):** CHECK OK (M10-T09)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077)
- **Next action:** review M11-T01 when the implementer returns; briefs are written just before each task (they depend on the previous task's code)

## Recent history (last 5, newest first)

- 2026-12-10 – Installer built locally from b9af155 by fin-78: BUILD OK, INSTALLER OK; DocSearch-Setup.exe 141,703,399 bytes, SHA-256 A6EF884D…C265D8; icon and system-folder fix seen in the packaged build
- 2026-12-10 – M11 planned at owner request: search options + agent command (D-080, D-081); later roadmap milestones +1; M10-T09 pushed
- 2026-12-10 – M10-T09 app icon done (review passed first round, CHECK OK); fin-78 told to build the installer
- 2026-12-10 – M10-T09 app icon added at owner request (page + magnifier on blue; tray icon with status dot); fin-78 holds the installer build until it is committed
- 2026-12-10 – Second PC indexed 0 files: packaged build reproduced it (folders marked system are skipped silently) plus a duplicate-path stop when CLI and daemon index together; owner asked for always-on logs, retention, RAM/CPU metrics and usage in the app → M10-T07 (D-077)
