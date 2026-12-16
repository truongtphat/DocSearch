<!-- Generated from CLAUDE.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->

# Antigravity notes

These are the project rules from `CLAUDE.md`, mirrored for Antigravity. Read them with this mapping:

- Skills named below live in `.agents/skills/` (copies); their harness scripts stay in `.claude/skills/<name>/scripts/`, run exactly as written.
- The orchestrator (Sonnet in the text) is the main agent; the Haiku implementer is the subagent `docsearch-implementer` (`.agents/agents/`).
- Never edit `.agents/` or this file: edit `.claude/` or `CLAUDE.md`, then run `py -3 .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py`.

---

# DocSearch – rules for coding agents

DocSearch is an offline Windows tool that indexes and searches 5,000+ PDF and Word files (Vietnamese + English).
Source of truth for *what* to build: [requirements/DocSearch.md](requirements/DocSearch.md).
Source of truth for *how* and *in what order*: [docs/](docs/).

## Start of every session

1. Read [docs/plan/STATE.md](docs/plan/STATE.md) first – it says exactly where work stopped and what to do next. Do **not** read the whole project to rebuild state.
2. If the user says **resume** / **continue** / **tiếp tục**, use skill `docsearch-resume`.
3. To run a milestone, use skill `docsearch-phase`.

## Workflow: Sonnet orchestrates, Haiku implements

| Role | Model | Owns |
| --- | --- | --- |
| Orchestrator + reviewer (`docsearch-phase`, `docsearch-resume`) | Sonnet | Briefs, review, plan ticks, `STATE.md`, decisions, changelog, architecture, git commits |
| Implementer (agent `docsearch-implementer`) | Haiku | Code + tests for one task, exactly as its brief says; progress notes in `docs/plan/progress/<ID>.md` |

Per task: brief (`docs/plan/briefs/<M>/<ID>.md`) → Haiku implements → Sonnet re-runs checks and reviews with `.claude/skills/docsearch-phase/review-checklist.md` → fix rounds (max 3) → Sonnet ticks the task, updates docs and STATE, then commits with `docsearch-commit` (`commit_tool.py task <ID>`).

**Changed files are recorded, never searched for:** the implementer lists every file it touches in the `## Files` manifest of `docs/plan/progress/<ID>.md`; the commit tool checks that list against git in one step and stages exactly those files; each commit is logged in the milestone ledger `docs/plan/changes/<M>.md`. Never `git add -A`.

Per milestone: when the gate passes, Sonnet runs `commit_tool.py push <M>` (`docsearch-commit`): all safety checks (clean tree, every ledger task committed, fast-forward only, no forbidden files, no-reply author emails, roadmap status table matches the plan), then tags `<M>-done` and **pushes to `origin main`**. Never push by hand, never force-push, never push at any other time unless the owner asks.

Never tick a task whose checks fail or whose review is not passed. If blocked, add `_(blocked: reason)_`, set STATE to `blocked`, and stop.

## Reference docs (read only the parts a task needs)

- [docs/plan/README.md](docs/plan/README.md) – milestones, status, task format.
- Milestone files, e.g. [docs/plan/M2-core-search.md](docs/plan/M2-core-search.md), and their briefs.
- [docs/architecture.md](docs/architecture.md) – layers, dependency rules, interfaces, DB schema.
- [docs/decisions.md](docs/decisions.md) – decisions already made. Do not re-open them silently.

## Keeping docs in sync – mandatory

| What changed | Update |
| --- | --- |
| Anything shipped by a task | Task **Result** line + [docs/changelog.md](docs/changelog.md) |
| A design choice, a deviation from the plan, a setting chosen by an experiment | New entry in [docs/decisions.md](docs/decisions.md) (use `docsearch-record-change`) |
| Layers, packages, interfaces, DB schema, process model | [docs/architecture.md](docs/architecture.md) |
| Scope or requirement change | [requirements/DocSearch.md](requirements/DocSearch.md) + decision entry + affected plan tasks |
| Product direction, future milestones (M12+), roadmap principles | [docs/roadmap.md](docs/roadmap.md) (milestone status table + later versions) |
| New / split / removed task | The milestone file (keep IDs stable; new tasks get the next free number) |
| Dev commands, setup, tooling | [docs/dev-guide.md](docs/dev-guide.md) |
| A new user-visible feature or a big change to how the main window looks | Re-record the README demo `docs/img/gui/readme-demo.gif` and refresh `docs/img/gui/readme-*.png` with `docsearch-gui-screenshot` (`demo_gif.py`, `gui_shots.py --out C:/Demo`); look at the frames before committing. Checked again at every milestone gate |
| Anything a visitor or user would notice: features, status, roadmap, requirements, install/usage, commands, privacy, licence | [README.md](README.md) – the public front page: only **what, why, how**, a short status line and links; keep it short. Details go to [docs/features.md](docs/features.md) (features, command line, privacy, requirements). Both written for people outside the project: plain language, no internal task IDs, no personal data. The milestone status table lives in `docs/roadmap.md` and must match `docs/plan/README.md` at every push |

## Code rules

- Python 3.12, `src/` layout, package `docsearch`. Type hints everywhere; `mypy --strict` clean; `ruff` clean.
- **Layers only depend downward** (enforced by import-linter):
  `cli`, `gui` → `services` → `index`, `search`, `scanning`, `extractors`, `ocr`, `jobs`, `platform`, `accuracy` → `text`, `domain`, `config`, `common`.
- Interfaces (`cli`, `gui`) contain no business logic; they call `services` only. Both must give identical results.
- Shared helpers go in `common/` (generic) or `text/` (text/Vietnamese). Never copy a helper into two modules – move it down a layer.
- New file types, OCR engines and preprocess steps are **plugins** behind a protocol + registry. Adding one must not edit core code.
- Small modules (aim < 300 lines), small functions, no global mutable state, dependencies passed in (constructor injection) so tests can fake them.
- **Leave touched code clean (owner rule).** A bug fix or feature that touches a module breaking these rules (too long, long functions, mixed concerns, duplication) refactors it in the same change instead of only appending. The refactor must not change behaviour: same public names (re-export what moved), same logic and order of side effects, existing tests pass unchanged (never edited to fit). Keep the fix and the refactor in separate, reviewable steps.
- Domain objects are frozen dataclasses in `domain/`. No SQL outside `index/`. No PyMuPDF outside `extractors/` and `ocr/`. No Win32 calls outside `platform/`.
- Errors: raise subclasses of `docsearch.common.errors.DocSearchError`; map to a `FailureReason` code at the service boundary. Never swallow an error silently – a file is either indexed or recorded as a failure.
- **Offline:** never import `socket`, `requests`, `urllib`, `http`, `httpx`, `aiohttp`, etc. The network-ban test fails the build.
- **Privacy:** logs contain paths and reason codes, never document text.
- **Originals are read-only.** Never open a user file for writing.
- Memory: stream (generators, per-page processing, batch commits). No list of all files or all pages in memory.

## Public repository – no sensitive data

This repo is **public on GitHub**. Everything committed is visible to everyone, forever (git history).

- **Never commit real documents** or anything derived from them: owner sample files, their text, real golden queries, real file/folder names, survey output with paths, OCR corrections, screenshots of real documents. Real data lives outside the repo at `$DOCSEARCH_REAL_DATA`; tests that need it use the `real_data` marker and skip when it is absent.
- **Reports from real data** go to `reports/real/` (git-ignored). Committed docs may contain only aggregate numbers (counts, percentages, timings) – never paths, names or text.
- **Test data is synthetic**: fictional companies, people and addresses; tax codes (MST) that deliberately fail the official checksum; no real phone numbers, bank accounts or ID numbers.
- **No personal data**: no emails, usernames, machine paths (`C:\Users\<name>`), staff names (use P1, P2, P3 in usability notes).
- **No secrets**: no tokens, keys, passwords, `.env` files. The app needs none – it is offline.
- Office files (`*.pdf`, `*.docx`, …), databases and logs are git-ignored; do not force-add them.
- `tests/test_repo_hygiene.py` (M0-T12) scans tracked files and fails the build on violations. Run it before every commit (the pre-commit hook does).

## Repeated work → skills

Project skills live in [.claude/skills/](.claude/skills/). Use them:

| Skill | Use for |
| --- | --- |
| `docsearch-phase` | Running a milestone: briefs → Haiku implements → Sonnet reviews → commit (default flow) |
| `docsearch-resume` | Continuing after a break/shutdown from STATE.md + git |
| `docsearch-commit` | Committing a task from its file manifest; pushing a milestone after automatic checks (one command each) |
| `docsearch-task` | Single-agent fallback for one task |
| `docsearch-extractor` | Adding a file-type plugin (PDF, .docx, .doc, .xlsx, …) |
| `docsearch-cli-command` | Adding a CLI command over a service |
| `docsearch-test-data` | Adding generated documents, golden queries, edge-case files |
| `docsearch-record-change` | Recording a decision / requirement change across docs |
| `docsearch-milestone-gate` | Verifying a milestone gate and closing the milestone |
| `docsearch-skill-authoring` | Creating or updating a skill and its harness scripts |
| `docsearch-gui-screenshot` | Screenshots of every GUI tab and dialog on a synthetic index, for UI review (needs the venv) |

### Skill policy (owner requirement – D-012)

Throughout implementation, anything repeatable is packed into a skill, and skills are maintained like code.

- **Create a skill** when a kind of work happens a second time, or when a procedure is multi-step, error-prone, or must be done identically every time (e.g. finding the next task, editing STATE.md, pre-push checks, generating a test set, adding a plugin).
- **Harness tools belong in the skill.** Deterministic steps are scripts inside the skill folder, not prose for the model to re-do by hand:
  ```
  .claude/skills/<name>/
    SKILL.md        # when to use, steps, which script to run, how to read its output
    scripts/*.py    # the harness tools (CLI with --help, clear exit codes)
    tests/test_*.py # tests for every script
    references/     # optional longer docs/templates loaded on demand
  ```
  Script rules: stdlib only (so they run with `py -3` before the venv exists) unless the skill states it needs the venv; offline; idempotent where possible; never print document text or personal data; typed; script and test file names unique across all skills. They are linted, type-checked and tested by `scripts/check.ps1`.
- **Maintain skills while working**: when code, docs, formats or commands a skill relies on change, or a skill misled you, missed a step or made you read more than needed, fix the skill (and its scripts/tests) in the same change. A stale skill is a bug.
- **Save tokens (D-090)**: SKILL.md and agent files ≤ 6 KB, descriptions ≤ 300 chars (`skill_lint.py` enforces). Keep the per-use path short; move rare steps, templates and examples to linked files read on demand; don't repeat CLAUDE.md; scripts print one line per result and details only on failure.
- **Register** every new skill in the table above and note it in the changelog. Follow `docsearch-skill-authoring`.
- **Antigravity mirror (D-099):** `.agents/` and `AGENTS.md` are generated from `.claude/` and this file. Never edit them; after changing a skill, agent or CLAUDE.md run `py -3 .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py` (`check.ps1` fails while the mirror is stale).
- The orchestrator checks for skill candidates at every task close and in every milestone gate retrospective.
