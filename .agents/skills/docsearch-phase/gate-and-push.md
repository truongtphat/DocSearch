# Gate and push (docsearch-phase §3)

## Gate
When only the gate task remains: STATE `stage: gate`; run skill `docsearch-milestone-gate` (you run it; you may dispatch Haiku for long measurement scripts with a short brief). Before committing the gate, make sure README.md (status line, install/usage) and docs/features.md (features, commands) describe what actually works now – no promises shown as done; the gate skill already updated the roadmap row in docs/roadmap.md. Commit the gate task like any task (`commit_tool.py task <gate ID> --type chore`), then push (below).

## Push (only after a passed gate – owner's standing instruction, D-010)
1. STATE `stage: pushing`, `Next action: push <M>` – commit this STATE change as part of the gate commit above (write it before that commit).
2. `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py push <M>` – one command: clean tree, every ledger task committed, fast-forward only, no forbidden files, no-reply author emails, docs/roadmap.md status table matches the plan, tag free → tags `<M>-done` and pushes. Never push by hand, never force.
3. Exit 0 → STATE `stage: milestone-done`, tag, next milestone named; history line (this STATE edit is committed with the next milestone's first commit).
   Exit 1 → STATE `blocked: <failed check>`; tell the user. Exit 3 (network/auth) → STATE `blocked: push failed – <reason>`; `docsearch-resume` re-runs step 2.

