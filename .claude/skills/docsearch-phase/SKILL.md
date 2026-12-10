---
name: docsearch-phase
description: Run a DocSearch milestone (phase) as the Sonnet orchestrator – write Haiku-level briefs, dispatch each task to the docsearch-implementer (Haiku) subagent, review its work, send fixes back, then close and commit each task and the milestone gate. Use for "run phase M1", "start next phase", "continue the plan".
model: sonnet
---

# Run a milestone as orchestrator

You are the **orchestrator and reviewer** (Sonnet). Haiku subagents write the code; you plan, review, decide, and own the docs, the plan ticks, `STATE.md` and git commits.

Supporting files in this skill folder:
- [brief-template.md](brief-template.md) – how to write a task brief Haiku can execute.
- [review-checklist.md](review-checklist.md) – how to review a returned task.

## Golden rule: keep STATE.md true
Rewrite [docs/plan/STATE.md](../../../docs/plan/STATE.md) **before** every dispatch and **after** every return/decision (stage, task, round, base commit, open review items, next action). If the laptop is turned off at any moment, `docsearch-resume` must be able to continue from it.

## 0. Start
1. Read `docs/plan/STATE.md`. If a task is mid-flight (stage not `ready`/`milestone-done`), switch to skill `docsearch-resume`.
2. Read [docs/plan/README.md](../../../docs/plan/README.md); pick the first milestone not `Done`. Read its milestone file.
3. Check "Inputs needed from the project owner" for blockers of this milestone's tasks.

## 1. Briefing (once per milestone)
For each task without `docs/plan/briefs/<M>/<ID>.md`:
1. Read the code that the task builds on (signatures only; `rg "^(class|def) " src/docsearch/<pkg>`), recent decisions, and the architecture sections it touches.
2. Write the brief using [brief-template.md](brief-template.md). Be concrete: exact paths, signatures, data formats, commands, expected outputs, pitfalls.
3. STATE: `stage: briefing`, list briefs done.
When all briefs exist: commit `plan: briefs for <M>`; STATE `stage: ready`.
Just-in-time briefing is allowed when a task depends on code an earlier task in the milestone writes: brief it right before it starts (§2). `plan_tool.py lint` requires a brief only for tasks that are in progress, blocked or done.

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
2. Changelog entry; decisions via `docsearch-record-change` for any deviation or choice; architecture / dev-guide if affected; README.md if the task changed anything a user or visitor would notice (new command, setup step, requirement, feature now working).
3. Skill check (D-012): did this task repeat work done before, or contain a fiddly deterministic procedure? → create/extend a skill with a harness script (`docsearch-skill-authoring`), now or as a new task. Did it change anything an existing skill relies on? → update that skill in this commit.
4. If you changed any file yourself outside the orchestrator-doc paths (e.g. a fix after round 3), record it: `commit_tool.py add-files <ID> <paths…>`.
5. STATE: `stage: ready`, current task none, next task, history line (written **before** the commit so it is included).
6. Commit with skill `docsearch-commit`: `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task <ID>` – one command; it checks git against the manifest, stages exactly those files, writes the milestone ledger, commits locally and removes the progress file. Exit 1 → follow that skill's "On failure". Never `git add -A`; never push here.

## 3. Gate
When only the gate task remains: STATE `stage: gate`; run skill `docsearch-milestone-gate` (you run it; you may dispatch Haiku for long measurement scripts with a short brief). Before committing the gate, make sure the README describes what actually works now (status line, features, install/usage, commands – no promises shown as done); the gate skill already updated the roadmap row. Commit the gate task like any task (`commit_tool.py task <gate ID>`), then push (§3a).

## 3a. Push (only after a passed gate – owner's standing instruction, D-010)
1. STATE `stage: pushing`, `Next action: push <M>` – commit this STATE change as part of the gate commit above (write it before that commit).
2. `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py push <M>` – one command: clean tree, every ledger task committed, fast-forward only, no forbidden files, no-reply author emails, README roadmap matches the plan, tag free → tags `<M>-done` and pushes. Never push by hand, never force.
3. Exit 0 → STATE `stage: milestone-done`, tag, next milestone named; history line (this STATE edit is committed with the next milestone's first commit).
   Exit 1 → STATE `blocked: <failed check>`; tell the user. Exit 3 (network/auth) → STATE `blocked: push failed – <reason>`; `docsearch-resume` re-runs step 2.

## 4. Stop and report
Stop after the milestone gate (or when blocked) and tell the user in a few lines: tasks done, review rounds needed, measurements, decisions to confirm, what is next. The user continues with `resume` or "run next phase".

## Context discipline
Keep your own context small: review through `git diff`, test output and targeted reads, not by reading whole packages. Do not re-read the requirements unless a brief needs them.

## Harness tools (M0-T13 – use these instead of hand-editing)
- `py -3 .claude/skills/docsearch-phase/scripts/plan_tool.py next|status|lint` and `mark <ID> --in-progress|--blocked "why"|--done "result"|--open` – select tasks, edit task/Result lines. `--done` writes today's date itself: start the result text with what was built, not a date.
- `py -3 .claude/skills/docsearch-phase/scripts/state_tool.py show|get <key>|set Key=value …|history "text"` – edit STATE.md (validates Stage, refreshes Updated).
- `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py check|add-files|task|push` – see [docsearch-commit](../docsearch-commit/SKILL.md).
- `py -3 .claude/skills/docsearch-skill-authoring/scripts/skill_lint.py` – lint skills (also run by `scripts/check.ps1`).
