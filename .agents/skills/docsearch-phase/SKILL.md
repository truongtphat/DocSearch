---
name: docsearch-phase
description: Run a DocSearch milestone as the Sonnet orchestrator – write briefs, dispatch each task to the docsearch-implementer (Haiku), review, send fixes back, close and commit each task and the gate. Use for "run phase M1", "start next phase", "continue the plan".
---

<!-- Generated from .claude/skills/docsearch-phase/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Run a milestone as orchestrator

You are the **orchestrator and reviewer** (Sonnet). Haiku subagents write the code; you plan, review, decide, and own the docs, the plan ticks, `STATE.md` and git commits.

Read on demand: [briefing.md](briefing.md) + [brief-template.md](brief-template.md) (§1), [review-checklist.md](review-checklist.md) (§2e), [gate-and-push.md](gate-and-push.md) (§3).

## Golden rule: keep STATE.md true
Rewrite [docs/plan/STATE.md](../../../docs/plan/STATE.md) **before** every dispatch and **after** every return/decision (stage, task, round, base commit, open review items, next action). If the laptop is turned off at any moment, `docsearch-resume` must be able to continue from it.

## 0. Start
1. Read `docs/plan/STATE.md`. If a task is mid-flight (stage not `ready`/`milestone-done`), switch to skill `docsearch-resume`.
2. Read [docs/plan/README.md](../../../docs/plan/README.md); pick the first milestone not `Done`. Read its milestone file.
3. Check "Inputs needed from the project owner" for blockers of this milestone's tasks.

## 1. Briefing (once per milestone)
Follow [briefing.md](briefing.md); then commit `docs(plan): add briefs for <M>`, STATE `stage: ready`.

## 2. Task loop
Repeat until every non-gate task in the milestone is `[x]`:

**a. Select** – next open task whose dependencies are `[x]` and not blocked. If none is runnable, set STATE `blocked` with the reason and stop (tell the user).

**b. Refresh brief** – if earlier tasks deviated (see their Result lines / decisions), update this brief first.

**c. Prepare** – `git status --short` must be clean (except `docs/plan/progress/`). If not clean and not explained by STATE, stop and ask the user. Record `git rev-parse --short HEAD` as base commit. Append `_(in progress)_` to the task line. STATE: `stage: implementing`, round 0.

**d. Dispatch** – Agent tool, `subagent_type: "docsearch-implementer"`, `model: "haiku"`, description `<ID> implement`, prompt:
```
Implement DocSearch task <ID>.
Brief: docs/plan/briefs/<M>/<ID>.md (read it completely first).
Base commit: <sha>. Progress file: docs/plan/progress/<ID>.md.
<"Partial work exists – inspect git diff and the progress file first." if resuming>
Reply with the report format from your instructions.
```
Wait for the completion notification. Do not do the task yourself in parallel.

**e. Review** – STATE `stage: reviewing`. Follow [review-checklist.md](review-checklist.md). Run checks **yourself**; never trust the report alone.

**f. Fix rounds** – if review finds problems:
- Write numbered, concrete items (file:line, what is wrong, what correct looks like, how to verify) into STATE "Open review items"; `stage: fixing`, round +1.
- Send them with SendMessage to the same implementer (it keeps its context). If it is gone, dispatch a new one with the brief + items + "partial work exists".
- Back to **e**. Maximum **3** rounds. After round 3: if the remaining issue is small and clear, fix it yourself and note it; otherwise set the task `_(blocked: …)_`, STATE `blocked`, and stop to ask the user.

**g. Close** – STATE `stage: closing`, then:
1. Tick the task `- [x]`, remove `_(in progress)_`, fill **Result** (date – what was built; files; deviations → D-NNN).
2. Changelog entry; decisions via `docsearch-record-change` for any deviation or choice; architecture / dev-guide if affected; public docs per the CLAUDE.md sync table (features.md, README, README demo GIF/screenshots).
3. Skill check (D-012, D-090): did this task repeat earlier work or contain a fiddly deterministic procedure? → create/extend a skill with a harness script (`docsearch-skill-authoring`). Did it change anything a skill relies on, or did a skill mislead, miss a step or make you read more than needed? → fix that skill in this commit, keeping it within its token budget.
4. If you changed any file yourself outside the orchestrator-doc paths (e.g. a fix after round 3), record it: `commit_tool.py add-files <ID> <paths…>`.
5. STATE: `stage: ready`, current task none, next task, history line (written **before** the commit so it is included).
6. Commit: `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task <ID> --type <type> [--summary "…"]` (skill `docsearch-commit`; exit 1 → its "On failure"). Never `git add -A`; never push here.

## 3. Gate and push
When only the gate task remains: STATE `stage: gate`, then follow [gate-and-push.md](gate-and-push.md).

## 4. Stop and report
Stop after the milestone gate (or when blocked) and tell the user in a few lines: tasks done, review rounds needed, measurements, decisions to confirm, what is next. The user continues with `resume` or "run next phase".

## Context discipline
Keep your own context small: review through `git diff`, test output and targeted reads, not by reading whole packages. Do not re-read the requirements unless a brief needs them.

## Harness tools (M0-T13 – use these instead of hand-editing)
- `py -3 .claude/skills/docsearch-phase/scripts/plan_tool.py next|status|lint` and `mark <ID> --in-progress|--blocked "why"|--done "result"|--open` – select tasks, edit task/Result lines. `--done` writes today's date itself: start the result text with what was built, not a date.
- `py -3 .claude/skills/docsearch-phase/scripts/state_tool.py show|get <key>|set Key=value …|history "text"` – edit STATE.md (validates Stage, refreshes Updated).
- `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py check|add-files|task|push` – see [docsearch-commit](../docsearch-commit/SKILL.md).
- `py -3 .claude/skills/docsearch-skill-authoring/scripts/skill_lint.py` – lint skills (also run by `scripts/check.ps1`).
