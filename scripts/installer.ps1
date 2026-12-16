# Compile the installer dist\DocSearch-Setup.exe (M6-T10) from build\installer.iss with Inno Setup 6,
# after building the app when dist\DocSearch is missing. Writes dist\installer.sha256.txt (size and
# SHA-256). Nothing is downloaded and nothing is installed here.
# Exit codes: 0 installer built; 1 build or compile failed; 3 Inno Setup (ISCC.exe) not found, so the
# installer is NOT COMPILED.
# Usage (from the project root):
#   powershell -ExecutionPolicy Bypass -File scripts/installer.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$appDir = "dist\DocSearch"
$script = "build\installer.iss"
$setup = "dist\DocSearch-Setup.exe"
$hashFile = "dist\installer.sha256.txt"
$exitNotCompiled = 3

function Find-Iscc {
    $onPath = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }
    # winget installs Inno Setup per user (%LOCALAPPDATA%\Programs) when not run as administrator.
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) { return $candidate }
    }
    return $null
}

function Write-HashFile([string]$path, [string]$file) {
    $item = Get-Item -LiteralPath $file
    $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    $lines = @(
        "file: $($item.Name)",
        "bytes: $($item.Length)",
        "sha256: $hash"
    )
    Set-Content -LiteralPath $path -Value $lines -Encoding ascii
    return $item.Length
}

# 1. The app must be built first (scripts/build.ps1, M6-T09).
Write-Host "== app build"
if (-not (Test-Path -LiteralPath $appDir)) {
    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "build.ps1")
    if ($LASTEXITCODE -ne 0) { Write-Host "INSTALLER FAILED at: app build (exit $LASTEXITCODE)"; exit 1 }
}
if (-not (Test-Path -LiteralPath (Join-Path $appDir "DocSearch.exe"))) {
    Write-Host "INSTALLER FAILED at: app build (dist\DocSearch\DocSearch.exe is missing)"
    exit 1
}
if (-not (Test-Path -LiteralPath "dist\prereq\SumatraPDF-install.exe")) {
    Write-Host "INSTALLER FAILED at: app build (dist\prereq\SumatraPDF-install.exe is missing; run scripts/build.ps1)"
    exit 1
}

# 2. The setup's own icon (SetupIconFile, D-096). Cheap, and it exists even when dist was built earlier.
Write-Host "== icon"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    Write-Host "INSTALLER FAILED at: icon (no .venv; run the setup in docs/dev-guide.md)"
    exit 1
}
& $py scripts\make_app_icon.py --kind installer --out build\icon\DocSearch-Setup.ico
if ($LASTEXITCODE -ne 0) { Write-Host "INSTALLER FAILED at: icon (exit $LASTEXITCODE)"; exit 1 }

# 3. Compile. Without Inno Setup the installer is not built; this is reported, never faked.
Write-Host "== compile"
$iscc = Find-Iscc
if (-not $iscc) {
    Write-Host "NOT COMPILED: Inno Setup 6 (ISCC.exe) was not found. Install Inno Setup 6 and run this script again."
    exit $exitNotCompiled
}
& $iscc $script
if ($LASTEXITCODE -ne 0) { Write-Host "INSTALLER FAILED at: compile (exit $LASTEXITCODE)"; exit 1 }
if (-not (Test-Path -LiteralPath $setup)) { Write-Host "INSTALLER FAILED at: compile ($setup is missing)"; exit 1 }

# 3. Size and checksum for the release notes (dist is git-ignored).
Write-Host "== checksum"
$bytes = Write-HashFile $hashFile $setup
Write-Host ("INSTALLER OK: {0} ({1:N1} MB)" -f $setup, ($bytes / 1MB))
Write-Host "Checksum file: $hashFile"
exit 0
