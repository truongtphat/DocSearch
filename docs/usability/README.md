# Usability session (M5)

Three finance staff try five common tasks in DocSearch without help. Problems found are fixed
before release (requirements, "Usability testing"). This folder holds everything needed to run it.

| File | Use |
| --- | --- |
| [script.md](script.md) | Setup commands, opening words, the five tasks, success criteria, facilitator notes |
| [findings-template.md](findings-template.md) | Table to fill in per participant (P1–P3) and task |
| `scripts/usability_targets.py` | Prints the five targets for a seed from synthetic set A |

## Ground rules

- Synthetic data only. The session uses set A from `docsearch_testkit` (seed 1). No real
  documents, no real file names, no screenshots of real documents (D-008).
- Participants are called P1, P2 and P3 everywhere, in notes and in the repository.
- Filled-in findings and any recordings stay outside the repository (`reports/real/` is
  git-ignored). Only aggregate numbers may be committed.

## Running the session (30 minutes)

| Time | Step |
| --- | --- |
| 0:00–0:05 | Set up before the participant arrives: section 1 of [script.md](script.md). Check the screen. |
| 0:05–0:08 | Opening words (script section 2). Participant sits at the keyboard. |
| 0:08–0:23 | Tasks 1–5, three minutes each at most, timer per task. Only "Please think aloud." |
| 0:23–0:26 | Closing question. Fill in the template row by row, while it is fresh. |
| 0:26–0:30 | Reset the session data folder before the next participant (below). |

Repeat for P1, P2 and P3. Use the same seed and the same targets for everyone, so results compare.
If one participant needs a different set, the session is not comparable: note it as a deviation.

**Between participants:** close the app, then delete the session index folder
(`%LOCALAPPDATA%\DocSearchSession`) and run the index command again. Do not delete set A; it is
the same for every participant. The index step takes a few minutes on set A.

## Turning findings into fix tasks

1. Count completed tasks (unaided, Y) and list every problem once, with its severity.
2. Each **blocker** and each **major** problem becomes a fix task. Minor problems are fixed when
   the fix is small; otherwise they go to the roadmap.
3. The orchestrator appends the fix tasks at the end of `docs/plan/M5-desktop-app.md` with the next
   free task IDs, and records the decision in `docs/decisions.md`. Do not renumber existing tasks.
4. A fix task names the problem in neutral words (for example "the export button is not found
   from the result list"), with the task number(s) it came from. It never names a participant or a
   document.
5. Re-run the affected task(s) with a new participant only after the fix task is done. The
   session is closed when no blocker or major problem is left open.

## Status

The preparation (this folder and the targets script) is done. The session itself needs three
finance staff and is run by the owner; the task stays blocked on owner until the findings are in.
