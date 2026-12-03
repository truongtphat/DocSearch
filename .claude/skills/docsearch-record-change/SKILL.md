---
name: docsearch-record-change
description: Record a DocSearch decision or change – design choice, deviation from plan, requirement/scope change, experiment result – consistently across decisions.md, requirements, plan, architecture and changelog.
---

# Record a change or decision

Use whenever something is decided that is not already written down: a library or setting choice, a deviation from a task's Files/Do list, an experiment result (e.g. OCR DPI), a scope change from the owner, or a dropped/added task.

## Steps
1. **Decision entry** – append to [docs/decisions.md](../../../docs/decisions.md) using the template, next free `D-NNN`, today's date, status `Accepted` (or `Proposed` if the owner must confirm). Include numbers when the decision came from a measurement.
2. **Superseding** – if it replaces an earlier decision, set the old one's status to `Superseded by D-NNN` (do not rewrite its text).
3. **Ripple updates** – edit every affected document in the same change:
   - Requirement or scope → [requirements/DocSearch.md](../../../requirements/DocSearch.md) (keep its style: short, plain).
   - Tasks → milestone file: add tasks (next free ID), mark dropped ones `- [x] ~~…~~ _(dropped → D-NNN)_`, adjust **Do/Done when**. Never renumber.
   - Design → [docs/architecture.md](../../../docs/architecture.md).
   - Owner inputs → "Inputs needed" list in [docs/plan/README.md](../../../docs/plan/README.md).
4. **Reference** – put `→ D-NNN` in the related task's **Result** line.
5. **Changelog** – mention the decision in the current task's changelog entry.
6. **Tell the user** – one line: what was decided and which docs changed. If status is `Proposed`, ask them to confirm.
