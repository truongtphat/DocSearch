# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-11
- **Milestone:** M11 – Search options and agent command
- **Current task:** none (next: M11-T08 · CLI = app parity for every option)
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M8 (tag M8-done, 2026-12-07)
- **Fix round:** 0 / 3
- **Base commit for current task:** 11bf928
- **Last good commit:** ace8ca8
- **Last committed task:** M11-T15
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** CHECK OK (M11-T15)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14)
- **Next action:** commit the M11-T08 brief, then dispatch

## Recent history (last 5, newest first)

- 2026-12-11 – M11-T15 recent/saved entries show their options (review passed first round; CHECK OK); M11-T08 brief written
- 2026-12-11 – M11-T14 Advanced panel done (review passed first round; CHECK OK); M11-T15 added (recent list shows options)
- 2026-12-11 – M11-T13 browse in the app done (review passed first round; CHECK OK); M11-T14 brief written
- 2026-12-11 – M11-T07 search options in the view model done (one fix round: always pass options; CHECK OK); M11-T13 brief written
- 2026-12-10 – M11-T07 split into T07 (view model), T13 (browse in the app), T14 (Advanced panel widgets); export follows the options (D-084); M11-T07 brief written
