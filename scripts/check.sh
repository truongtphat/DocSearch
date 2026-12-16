#!/usr/bin/env bash
# Same checks as scripts/check.ps1, for Git Bash on Windows.
set -e
cd "$(dirname "$0")/.."
PY=".venv/Scripts/python"

echo "== ruff lint"
"$PY" -m ruff check src tests .claude/skills
echo "== ruff format"
"$PY" -m ruff format --check src tests .claude/skills
echo "== mypy"
"$PY" -m mypy
echo "== imports"
".venv/Scripts/lint-imports.exe"
echo "== pytest"
"$PY" -m pytest -q -m "not slow and not ocr and not gui and not windows and not real_data"
echo "== antigravity"
"$PY" .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py check

shopt -s globstar nullglob
skill_scripts=(.claude/skills/*/scripts/*.py .claude/skills/*/scripts/**/*.py)
if [ ${#skill_scripts[@]} -gt 0 ]; then
  echo "== mypy skill scripts"
  "$PY" -m mypy --strict "${skill_scripts[@]}"
fi
echo "CHECK OK"
