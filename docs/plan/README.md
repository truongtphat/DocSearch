# DocSearch – Detailed build plan

Derived from [../../requirements/DocSearch.md](../../requirements/DocSearch.md). Architecture: [../architecture.md](../architecture.md).

## Milestones

Each milestone is done only when its gate task passes (skill `docsearch-milestone-gate`).

| # | Milestone | File | Status | Gate |
| --- | --- | --- | --- | --- |
| M0 | Foundation and test harness | [M0-foundation-harness.md](M0-foundation-harness.md) | Done (2026-12-03) | Harness runs end to end on generated files and writes a report |
| M1 | Setup and survey | [M1-setup-survey.md](M1-setup-survey.md) | Done (2026-12-03) | Survey runs on the real folder; results set OCR priorities |
| M2 | Core search (text PDFs) | [M2-core-search.md](M2-core-search.md) | Done (2026-12-04) | 100% text accuracy and recall on text PDFs; normalizer tests pass |
| M3 | OCR pipeline | [M3-ocr-pipeline.md](M3-ocr-pipeline.md) | Done (2026-12-04) | CER + scan recall targets on sets A, B; zero silent skips on C; < 1.5 GB |
| M4 | Word files | [M4-word-files.md](M4-word-files.md) | Done (2026-12-04) | Extractor tests pass on real .docx and .doc |
| M5 | Desktop app | [M5-desktop-app.md](M5-desktop-app.md) | Done (2026-12-05), usability session pending | Same results as CLI; responsive during OCR; 3 staff pass 5 tasks |
| M6 | Polish and packaging | [M6-polish-packaging.md](M6-polish-packaging.md) | Done (2026-12-05), clean-VM test pending | Clean install + full suite on fresh 8 GB Windows, offline, zero outbound |
| M7 | Later formats | [M7-later.md](M7-later.md) | Done (2026-12-05) | .xlsx plugin added without touching core |
| M8 | UI refresh | [M8-ui-refresh.md](M8-ui-refresh.md) | Done (2026-12-07) | Every screen themed; Overview numbers equal `docsearch status`; results grouped by file (CLI = GUI); Word layout preview with original untouched; user guide (VI + EN); CLI parity and responsiveness kept |
| M9 | Installer prerequisites and archive extraction | [M9-installer-prereqs.md](M9-installer-prereqs.md) | Done (2026-12-07) | Setup offers SumatraPDF from a bundled copy with the user's approval, offline; per-user install found by the app; Windows 10+ check; licence notices; on request, .zip/.7z/.rar extracted into new folders next to them (CLI = GUI), nothing overwritten, archives unchanged |
| M10 | Installer build in GitHub CI | [M10-ci-installer.md](M10-ci-installer.md) | Done (2026-12-07) | Every build input downloaded from its official source and refused unless its SHA-256 matches; GitHub builds and compiles the installer on milestone tags and on request; artifact kept 90 days; draft release published by the owner (D-076) |
| M11 | Search options and agent command | [M11-search-options.md](M11-search-options.md) | Done (2026-12-11) | Every match type, period, browse and sort identical in CLI and app; golden queries pass, default recall unchanged, speed budget kept; JSON schema and exit codes tested; agent command names only real flags (D-080, D-081) |
| M12 | Tool server for AI agents (MCP) | [M12-mcp-agents.md](M12-mcp-agents.md) | Done (2026-12-16) | MCP protocol tests pass; a real agent app connects over stdio; off by default, cloud warning accepted before enabling, each agent app approved and revocable; no document text without text access (canary leak test); injection corpus causes no write; tools = CLI on the golden queries; speed budget kept (D-086) |
| M13 | E-invoice data and the Invoices view | [M13-einvoice-data.md](M13-einvoice-data.md) | In progress | Every e-invoice XML field read exactly on the synthetic set, broken invoices carry exactly the expected flags, unsafe XML refused with a reason; every real XML read or recorded; owner spot-check of 20 invoices; CLI = app for every invoice filter; JSON schema tested; speed budgets kept (D-085, D-086) |
| M14 | Office-first UI refresh | [M14-office-ui.md](M14-office-ui.md) | Done (2026-12-23) | Every screen themed (light + dark), bundled fonts with fallback; results unchanged and the search explanation and match kinds identical in CLI and app; keyboard loop; screenshots at 100/125/150 % in both themes with no clipped diacritics; every current feature reachable; user guides and README demo updated (D-103) |
| M15 | Contract and invoice fields from PDFs, scans and Word files | [M15-document-fields.md](M15-document-fields.md) | In progress | Field precision and recall targets on held-out layouts and on hand-checked real contracts; every value shows its page and how sure it is; no invoice counted twice; confirmed values survive a re-index; CLI = app (D-114) |
| M23 | Lower memory use and a quieter indexer (runs after M15) | [M23-lower-memory.md](M23-lower-memory.md) | Not started | OCR peak at least 150 MB lower; at most 120 MB reserved after start (command line, MCP server, indexer); OCR accuracy kept, also under coloured stamps; copies keep their colours; at most 13 full passes in an idle hour; new scans still read at once |

Status values: `Not started` · `In progress` · `Done (YYYY-MM-DD)`.

Ideas written down but not scheduled: [backlog.md](backlog.md).

M23 runs right after M15; its number is only the next free one. Beyond that (feature level only, planned in detail when started; renumbered by D-064, D-072, D-075, D-080, D-085, D-086 and D-103): M16 finance checks, M17 meaning-based search, M18 cited local AI assistant, M19 optional cloud AI behind a privacy gateway (also the default for agent apps with text access), M20 built-in finance agent, M21 small-team use and data exchange, M22 plugin ecosystem – see [../roadmap.md](../roadmap.md). Each milestone adds agent tools for what it builds. When one starts, create its milestone file here with tasks and gate, then briefs.

## How work runs (and resumes)

- **[STATE.md](STATE.md)** – the one resume pointer: current milestone, task, stage, base commit, open review items, next action. Rewritten at every stage change.
- **Briefs** – `briefs/<M>/<ID>.md`: detailed, step-by-step instructions for the Haiku implementer (preconditions, exact files, signatures, tests, verify commands with expected output, self-check). Written by Sonnet at the start of each milestone so they match the real code. M0 briefs are ready.
- **Progress notes** – `progress/<ID>.md` (git-ignored): the implementer appends a line after each brief step, so an interrupted task continues at the right step.
- **Commits and pushes** – skill `docsearch-commit`. Each task's changed files are recorded while working (`## Files` in its progress file); `commit_tool.py task <ID>` commits exactly those and logs them in [changes/](changes/) `<M>.md`. After a gate passes, `commit_tool.py push <M>` runs every safety check, tags `<M>-done` and pushes (never force). No repo scanning at commit time.
- **Skills** – `docsearch-phase` runs a milestone; `docsearch-resume` continues after a break. Type `resume` (plain word – `/resume` is Claude Code's built-in conversation picker).

## Task format

Every task in a milestone file looks like this. Keep IDs stable; never renumber.

```markdown
- [ ] **M2-T03 · Vietnamese normalizer**
  - **Files:** `src/docsearch/text/normalize.py`, `tests/unit/text/test_normalize.py`
  - **Depends on:** M0-T02
  - **Do:** what to build, in bullet points.
  - **Done when:** checkable acceptance criteria.
  - **Result:** _(filled on completion: YYYY-MM-DD – summary, files, deviations → D-NNN)_
```

States:

| State | How it looks |
| --- | --- |
| Open | `- [ ] **M2-T03 · …**` |
| In progress | `- [ ] **M2-T03 · …** _(in progress)_` |
| Blocked | `- [ ] **M2-T03 · …** _(blocked: needs sample files)_` |
| Done | `- [x] **M2-T03 · …**` and the **Result** line filled |
| Dropped | `- [x] ~~**M2-T03 · …**~~ _(dropped → D-NNN)_` |

Find open tasks: `rg "^- \[ \] \*\*M" docs/plan`.

## Rules

- Do tasks in dependency order; within a milestone, lower numbers first unless dependencies allow parallel work.
- A task is done only when `scripts/check.ps1` passes **and** docs are updated (see [CLAUDE.md](../../CLAUDE.md)).
- Changes to scope, order or approach → `docsearch-record-change` skill → entry in [../decisions.md](../decisions.md).
- New work discovered mid-task → add a new task at the end of the right milestone with the next free ID.

## Inputs needed from the project owner

These block specific tasks. Tick when received.

- [ ] Python 3.12 installed (`winget install Python.Python.3.12`) – blocks M0-T01 (see D-005)
- [x] Project root is the GitHub clone (`.git` with `origin` in the project root) – blocks M0-T01
- [x] Commit email set to the GitHub no-reply address (public repo, repo-local config) – before the first commit
- [ ] Licence approach confirmed (MIT source + AGPL notice for builds) – D-009
- Real samples and real queries go in a folder **outside the repo**; set `DOCSEARCH_REAL_DATA` to it (D-008)
- [x] Real sample files (set B, 67 documents) – added 2026-12-04; a larger set still welcome for M4-T06
- [x] Correct text for scanned pages – 3 pages done 2026-12-04; 10+ wanted for a stronger CER (D-048)
- [ ] 30–50 real searches with expected file and page – 10 drafted 2026-12-04; more wanted (D-048)
- [ ] Run `docsearch survey` on the real folder and share the report – owed since the M1 gate (D-021); fills docs/survey-results.md
- [ ] Decision on default OCR mode (proposed: index-only + copies on demand) – see D-002
- [ ] 3 finance staff available for a usability session – blocks M5-T12
- [x] Inno Setup 6 installed on the build PC (`winget install --id JRSoftware.InnoSetup`) – blocks M9-T05 (and the M6 clean-VM test)
- [x] SumatraPDF 64-bit installer downloaded once from the official site to `%LOCALAPPDATA%\DocSearchDev\sumatra\SumatraPDF-install.exe` – blocks M9-T02 (D-072)
- [x] A Windows user account without SumatraPDF for the install test – blocks M9-T05 (the owner's account, 2026-12-07)
- [x] 7-Zip console files `7z.exe` + `7z.dll` (64-bit, from an official 7-Zip install) copied once to `%LOCALAPPDATA%\DocSearchDev\7zip\` – blocks M9-T07 (D-073)
- [ ] A copy of real e-invoice XML files (with their PDFs) in a folder under `DOCSEARCH_REAL_DATA` – blocks the real-data part of M13-T13 (D-085)
- [ ] Spot check of 20 real invoices against their PDFs (sheet prepared by M13-T13) – needed for the M13 gate (D-085)
- [x] Confirm D-114 (M15: contracts before invoices, a switch in the Invoices tab, no line items) – blocks M15-T01 – done 2026-12-23
- [x] About 15 real contracts with their fields checked (sheet filled in by Claude from the documents, looked over and confirmed by the owner) – blocks M15-T16 – done 2026-12-27
- [x] Confirm the M23 plan (full check every 5 minutes instead of 30 seconds while folder watching works; Python stays) – blocks M23-T01 – done 2026-12-27 (D-125)
- [ ] Review of the Vietnamese cloud-warning text for AI agents (M12-T06, D-086)
- [x] An MCP agent app (e.g. Claude Desktop or Claude Code) on the owner's PC to connect at the M12 gate (D-086) – done 2026-12-16 with Claude Code
