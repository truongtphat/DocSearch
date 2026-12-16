$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = ".\.venv\Scripts\python.exe"
$linter = ".\.venv\Scripts\lint-imports.exe"
$steps = @(
  @("ruff lint",   $py, @("-m","ruff","check","src","tests",".claude/skills")),
  @("ruff format", $py, @("-m","ruff","format","--check","src","tests",".claude/skills")),
  @("mypy",        $py, @("-m","mypy")),
  @("imports",     $linter, @()),
  @("pytest",      $py, @("-m","pytest","-q","-m","not slow and not ocr and not gui and not windows and not real_data")),
  @("pytest gui",  $py, @("-m","pytest","-q","-m","gui and not slow and not ocr")),
  @("plan lint",   $py, @(".claude/skills/docsearch-phase/scripts/plan_tool.py","lint")),
  @("skill lint",  $py, @(".claude/skills/docsearch-skill-authoring/scripts/skill_lint.py")),
  @("antigravity", $py, @(".claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py","check"))
)
foreach ($s in $steps) {
  Write-Host "== $($s[0])"
  & $s[1] @($s[2])
  if ($LASTEXITCODE -ne 0) { Write-Host "CHECK FAILED at: $($s[0])"; exit $LASTEXITCODE }
}
# Skill harness scripts (D-012): type-check them when any exist
$skillScripts = @(Get-ChildItem .claude/skills -Recurse -Filter *.py -ErrorAction SilentlyContinue |
    Where-Object { $_.Directory.Name -eq "scripts" } | ForEach-Object { $_.FullName })
if ($skillScripts.Count -gt 0) {
  Write-Host "== mypy skill scripts"
  & $py -m mypy --strict @skillScripts
  if ($LASTEXITCODE -ne 0) { Write-Host "CHECK FAILED at: mypy skill scripts"; exit $LASTEXITCODE }
}
Write-Host "CHECK OK"
