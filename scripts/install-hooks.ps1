$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
git config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) { Write-Host "Failed to set core.hooksPath"; exit $LASTEXITCODE }
Write-Host "Git hooks installed: core.hooksPath = $(git config core.hooksPath)"
Write-Host "The pre-commit hook runs tests/test_repo_hygiene.py before each commit."
