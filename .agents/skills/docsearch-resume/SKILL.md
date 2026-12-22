---
name: docsearch-resume
description: Resume DocSearch work after a break – rebuild state from docs/plan/STATE.md and git (never the whole project), re-verify in-flight work, continue the docsearch-phase loop. Use for "resume", "continue", "tiếp tục", or a session start with unfinished plan work.
---

<!-- Generated from .claude/skills/docsearch-resume/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Resume work

Principle: **STATE.md says where we were; git says what is really on disk; checks say whether it is good.** Never mark anything done because STATE says so – re-verify.

## 1. Read the pointer (only this first)
Read [docs/plan/STATE.md](../../../docs/plan/STATE.md). Do not read the requirements, architecture or other milestone files yet.

## 2. Reality check
Run:
- `git log --oneline -5`
- `git status --short`
- `rg -n "_\(in progress\)_|_\(blocked" docs/plan`
- if STATE names a progress file: read `docs/plan/progress/<ID>.md`

Compare with STATE:
| Situation | Meaning | Do |
| --- | --- | --- |
| HEAD == last good commit, tree clean, stage `ready` | Clean stop | Continue at next task |
| Uncommitted changes in the task's files | Implementation or fix round was interrupted | Resume that task (step 4) |
| HEAD is newer than last good commit and message is `<type>(<ID>): …` (or legacy `<ID>: …`) | Close step committed but STATE not updated | Verify that task is ticked + changelog; fix STATE |
| Uncommitted changes in unrelated files | Someone (user) edited | Ask the user before touching them |
| No git repo yet | M0-T01 not done | Start M0-T01 |
If STATE and git disagree, trust git, then rewrite STATE to match.

## 3. Health check
Run `.venv\Scripts\python .claude/skills/docsearch-phase/scripts/parallel_check.py` (all steps of `scripts/check.ps1`, in parallel). Record the result in STATE.
- Committed code fails with a clean tree → regression: add a fix item for the current/last task before new work.

## 4. Continue by stage
| Stage | Action |
| --- | --- |
| `ready` / `milestone-done` | Continue skill `docsearch-phase` §2 (or §1 if the next milestone has no briefs) |
| `briefing` | Write the remaining briefs (`docsearch-phase` §1) |
| `implementing` / `fixing` | The subagent is gone. Dispatch a new `docsearch-implementer` (model haiku) with: brief path, base commit, progress file, open review items from STATE, and "Partial work exists – inspect git diff and the progress file first; continue, do not restart unless broken". Then review normally. |
| `reviewing` | Redo the whole review from scratch with `review-checklist.md` (a half-done review is not trusted) |
| `closing` | If `git log -1` already shows `<type>(<ID>): …`, the commit happened – only fix STATE. Otherwise re-run check.ps1, finish the remaining doc steps, then `commit_tool.py task <ID>` (`docsearch-commit`) |
| `gate` | Re-run the gate from the start (`docsearch-milestone-gate`) |
| `pushing` | Run `commit_tool.py push <M>` (`docsearch-commit`); if it reports the tag already on the remote, the push completed – just fix STATE |
| `blocked` | Tell the user exactly what is needed (from "Waiting on owner"); stop unless it is now resolved. A blocked push is retried via `docsearch-phase` [gate-and-push.md](../docsearch-phase/gate-and-push.md) once the cause is fixed |

## 5. Tell the user, then go
One or two lines: where work stopped, what was verified, what happens now. Then continue the `docsearch-phase` loop until the milestone ends or something blocks.

## Harness tools (M0-T13 – use these instead of hand-editing)
- `py -3 .claude/skills/docsearch-phase/scripts/plan_tool.py next|status|lint` and `mark <ID> --in-progress|--blocked "why"|--done "result"|--open` – select tasks, edit task/Result lines.
- `py -3 .claude/skills/docsearch-phase/scripts/state_tool.py show|get <key>|set Key=value …|history "text"` – edit STATE.md (validates Stage, refreshes Updated).
- `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py check|add-files|task|push` – see [docsearch-commit](../docsearch-commit/SKILL.md).
- `py -3 .claude/skills/docsearch-skill-authoring/scripts/skill_lint.py` – lint skills (also run by `scripts/check.ps1`).
