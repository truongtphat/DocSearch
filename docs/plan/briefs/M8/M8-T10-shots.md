# M8-T10 (gate helper) · Screenshot harness: preview pane and dark mode

**Milestone:** M8 · **For:** gate M8-T10 rows "Preview pane seen" and "Windows dark mode (D-068)" · **Skill:** `docsearch-gui-screenshot` (follow `docsearch-skill-authoring`)

## Goal
`gui_shots.py` also captures the Search tab with a result selected and its preview shown – once for a PDF result and once for a Word result – and can run with Qt forced into dark colour scheme, to prove the theme ignores it.

## Read first
- `.claude/skills/docsearch-gui-screenshot/SKILL.md`, `scripts/gui_shots.py`, `tests/test_gui_shots.py`.
- `src/docsearch/gui/views/search_page.py`, `src/docsearch/gui/widgets/result_list*.py`, `src/docsearch/gui/viewmodels/preview_vm.py` (how a selected result loads the preview; `busy`/`preparing` flags).

## Steps
1. New screens `<lang>-search-preview-pdf.png` and `<lang>-search-preview-word.png`: after the existing search, select (through the view model / view API the GUI itself uses, not by mouse coordinates) the first result whose file is a PDF, wait until the preview view model is no longer busy/preparing (bounded wait, e.g. 90 s for Word, which may start Microsoft Word; fail the screen with a clear message on timeout), settle, grab the main window. Same for the first Word (.docx) result. If no Word result exists in the corpus for the sample word, search for a word known to be in a generated .docx (read it from the docx the corpus copies, like `_sample_word` does for PDF). When Microsoft Word is not installed the Word screen still works (text preview with the note) – that is fine.
2. Result rows show the work-folder path; it is inside `--out` (already so). Keep that.
3. Option `--dark`: before creating widgets, force the dark scheme with `QApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark)` (PySide6 6.12), then `apply_theme` as usual; output names get a `-dark` suffix (`vi-overview-dark.png`, …). Document in SKILL.md that this stands in for Windows dark mode (D-068).
4. Expected-file list, `--help`, SKILL.md (screens table, new option, how to read the output) updated. Tests: unit test for the name suffix / expected names with `--dark`; the end-to-end test expects the two new preview screens (keep its timeout sane; raise it if needed with a comment giving measured time).
5. Do not touch `src/` except if a tiny public accessor is unavoidable – then say why in the report.

## Verify
- `.venv\Scripts\python .claude/skills/docsearch-gui-screenshot/scripts/gui_shots.py --out reports/screens --lang vi` and `--lang en`, and `--lang vi --dark` → exit 0, no BLANK lines, preview PNGs present.
- `.venv\Scripts\python -m pytest -q .claude/skills/docsearch-gui-screenshot/tests` → pass.
- ruff check / format --check / mypy --strict on the skill folder; `py -3 .claude/skills/docsearch-skill-authoring/scripts/skill_lint.py` → OK.
- Do not run scripts/check.ps1 (the orchestrator will). Progress + `## Files` manifest in `docs/plan/progress/M8-T10.md`.
