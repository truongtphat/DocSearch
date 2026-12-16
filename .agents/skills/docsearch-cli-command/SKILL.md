---
name: docsearch-cli-command
description: Add or change a DocSearch Typer CLI command (survey, index, search, open, status, pause, resume, accuracy-report, config…) as a thin layer over a service method, with tests.
---

<!-- Generated from .claude/skills/docsearch-cli-command/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Add a CLI command

Rule: the command parses arguments and formats output. **All logic lives in a `services/` method** that the GUI can call too.

## Steps
1. **Service first** – add/extend a method in `src/docsearch/services/<area>.py`. Inputs and outputs are domain objects or plain dataclasses (no Typer/Rich types). Unit-test it directly.
2. **Wire** – if the service needs new dependencies, construct them in `services/container.py` (composition root) only.
3. **Command** – `src/docsearch/cli/commands/<name>_cmd.py`:
   - Typer function with typed options and help text; register it in `cli/app.py`.
   - Get the service from the container; call it; render with helpers in `cli/output.py` (tables, progress, colours).
   - Support global `--json` for machine-readable output where it makes sense. JSON of `search` and `status` is a public contract: carry `schema_version`, only add keys, and document every key in [docs/cli-json.md](../../../docs/cli-json.md) (a test compares the output with it).
   - Exit codes from `cli/output.py` (`ExitCode`: 0 ok, 1 failure, 2 usage, 3 config, 4 all source folders offline, 5 search found nothing (D-083); a run that finishes with some failed files still exits 0 and prints the failed count, D-032). Map `DocSearchError` to a friendly message; never print a traceback unless `--verbose`.
   - Never print document text except search snippets.
4. **Tests** – `tests/cli/test_<name>_cmd.py` with `typer.testing.CliRunner` and a temp data dir: help text, happy path, bad input, `--json` shape.
5. **Docs** – update the command table in [docs/dev-guide.md](../../../docs/dev-guide.md) with an example; changelog.
