# Briefing (docsearch-phase §1)

Once per milestone, before the task loop.

For each task without `docs/plan/briefs/<M>/<ID>.md`:
1. Read the code that the task builds on (signatures only; `rg "^(class|def) " src/docsearch/<pkg>`), recent decisions, and the architecture sections it touches.
2. Write the brief using [brief-template.md](brief-template.md). Be concrete: exact paths, signatures, data formats, commands, expected outputs, pitfalls.
3. STATE: `stage: briefing`, list briefs done.
When all briefs exist: commit `docs(plan): add briefs for <M>`; STATE `stage: ready`.
Just-in-time briefing is allowed when a task depends on code an earlier task in the milestone writes: brief it right before it starts (§2). `plan_tool.py lint` requires a brief only for tasks that are in progress, blocked or done.

