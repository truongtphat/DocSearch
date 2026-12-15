# Commit messages (D-089)

Every commit follows [Conventional Commits](https://www.conventionalcommits.org/) and the usual git rules:

```
<type>(<scope>): <summary>

<body: what changed and why, wrapped at 72>

Co-Authored-By: …
```
- **Subject** ≤ 72 characters (aim for 50), imperative ("add", "fix", not "added", "adds"), lower-case first letter, no final period.
- **Types:** `feat` new behaviour · `fix` bug fix · `docs` docs and plan only · `test` tests only · `refactor` no behaviour change · `perf` speed · `build` packaging, installer, dependencies · `ci` workflows · `chore` tooling, skills, housekeeping · `style` formatting · `revert`. Add `!` after the scope for a breaking change (for example a config or DB format users must migrate).
- **Scope:** the task ID for task commits (the tool sets it); otherwise the area: `plan`, `skills`, `agents`, `readme`, `decisions`, `release`.
- **Body:** optional for trivial commits; otherwise say what changed and why, not how.

| Commit | Message |
| --- | --- |
| Task (tool) | `feat(M12-T02): add agent tools` |
| Gate task (tool) | `commit_tool.py task M12-T09 --type chore --summary "pass the M12 gate"` |
| Briefs | `docs(plan): add briefs for M12` |
| Decision / plan change | `docs(plan): move e-invoices to M13 (D-086)` |
| Skill change | `chore(skills): use conventional commit messages` |
| STATE fix-up | `docs(plan): mark M11 done in STATE` |

Commits made before D-089 use the old `<ID>: <title>` and `plan: …` forms; history is not rewritten.
