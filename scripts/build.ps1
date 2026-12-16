# Build the one-folder Windows app dist\DocSearch (M6-T09): DocSearch.exe (desktop) and docsearch-cli.exe
# (CLI), with the OCR data, the translations and the licence texts. Exit 0 only when the build
# and every smoke check pass. Usage (from the project root):
#   powershell -ExecutionPolicy Bypass -File scripts/build.ps1 [-TessdataModel fast|best]
#       [-TessdataDir <folder>] [-TesseractDir <folder>] [-SevenZipDir <folder>] [-SumatraInstaller <file>]
# The SumatraPDF 64-bit installer is copied to dist\prereq (outside the app folder) and offered by
# the setup (D-072); the build never runs it. 7-Zip (7z.exe, 7z.dll, License.txt) is bundled for
# .7z and .rar archives (D-073). See docs/dev-guide.md.
param(
    [ValidateSet("fast", "best")] [string]$TessdataModel = "fast",
    [string]$TessdataDir = (Join-Path $env:LOCALAPPDATA "DocSearchDev\tessdata_$TessdataModel"),
    [string]$TesseractDir = "C:\Program Files\Tesseract-OCR",
    [string]$SevenZipDir = (Join-Path $env:LOCALAPPDATA "DocSearchDev\7zip"),
    [string]$SumatraInstaller = (Join-Path $env:LOCALAPPDATA "DocSearchDev\sumatra\SumatraPDF-install.exe")
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$py = ".\.venv\Scripts\python.exe"
$appDir = "dist\DocSearch"
$gui = Join-Path $appDir "DocSearch.exe"
$cli = Join-Path $appDir "docsearch-cli.exe"
$work = "build\work"
$smokeRoot = Join-Path $work "smoke"
$smokeLimitSeconds = 30
$prereqDir = "dist\prereq"
$sumatraCopy = Join-Path $prereqDir "SumatraPDF-install.exe"

function Fail-Build([string]$step, [string]$detail) {
    Write-Host "BUILD FAILED at: $step $detail"
    exit 1
}

# True when the file starts with the two bytes "MZ" (a Windows program). The file is never run.
function Test-WindowsProgram([string]$path) {
    $magic = Get-Content -Path $path -Encoding Byte -TotalCount 2
    return ($magic.Count -eq 2 -and $magic[0] -eq 77 -and $magic[1] -eq 90)
}

# True when the Windows program is 64-bit (PE machine type 0x8664). Reads the file, never runs it.
function Test-X64Program([string]$path) {
    $bytes = [System.IO.File]::ReadAllBytes((Resolve-Path $path).Path)
    $peOffset = [BitConverter]::ToInt32($bytes, 0x3C)
    return ([BitConverter]::ToUInt16($bytes, $peOffset + 4) -eq 0x8664)
}

# Runs a program with the venv off PATH and no PYTHONHOME / PYTHONPATH, as on a machine
# without Python. Returns the process exit code and the text it printed.
function Invoke-Packaged([string]$exe, [string[]]$arguments) {
    $savedPath = $env:PATH
    $savedHome = $env:PYTHONHOME
    $savedPythonPath = $env:PYTHONPATH
    try {
        $env:PATH = (($env:PATH -split ";") | Where-Object { $_ -and ($_ -notmatch "\.venv") }) -join ";"
        Remove-Item Env:\PYTHONHOME -ErrorAction SilentlyContinue
        Remove-Item Env:\PYTHONPATH -ErrorAction SilentlyContinue
        $output = & $exe @arguments | Out-String
        return @{ Code = $LASTEXITCODE; Text = $output }
    }
    finally {
        $env:PATH = $savedPath
        if ($null -ne $savedHome) { $env:PYTHONHOME = $savedHome }
        if ($null -ne $savedPythonPath) { $env:PYTHONPATH = $savedPythonPath }
    }
}

function Get-SizeReport {
    $files = Get-ChildItem -Path $appDir -Recurse -File
    $total = ($files | Measure-Object -Property Length -Sum).Sum
    Write-Host ("Total size: {0:N1} MB ({1} files)" -f ($total / 1MB), $files.Count)
    Write-Host "Top 10 folders by size (MB):"
    $files | Group-Object { $_.DirectoryName } | ForEach-Object {
        [pscustomobject]@{
            Folder = $_.Name.Substring((Get-Location).Path.Length + 1)
            MB = [math]::Round((($_.Group | Measure-Object -Property Length -Sum).Sum) / 1MB, 1)
        }
    } | Sort-Object MB -Descending | Select-Object -First 10 | Format-Table -AutoSize | Out-String | Write-Host
}

# 1. Preconditions
Write-Host "== preconditions"
if (-not (Test-Path $py)) { Fail-Build "preconditions" "(no .venv; run the setup in docs/dev-guide.md)" }
& $py -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { Fail-Build "preconditions" "(PyInstaller is not installed in .venv)" }
$tesseractExe = Join-Path $TesseractDir "tesseract.exe"
if (-not (Test-Path $tesseractExe)) { Fail-Build "preconditions" "(missing $tesseractExe)" }
if (-not (Test-Path $SumatraInstaller -PathType Leaf)) {
    Fail-Build "preconditions" "(missing SumatraPDF installer $SumatraInstaller; see docs/dev-guide.md)"
}
if (-not (Test-WindowsProgram $SumatraInstaller)) {
    Fail-Build "preconditions" "($SumatraInstaller is not a Windows program; see docs/dev-guide.md)"
}
$sumatraVersion = (Get-Item $SumatraInstaller).VersionInfo.ProductVersion
if (-not $sumatraVersion) { $sumatraVersion = "unknown" }
foreach ($name in @("vie.traineddata", "eng.traineddata", "osd.traineddata")) {
    if (-not (Test-Path (Join-Path $TessdataDir $name))) {
        Fail-Build "preconditions" "(missing $name in $TessdataDir)"
    }
}
foreach ($name in @("7z.exe", "7z.dll", "License.txt")) {
    if (-not (Test-Path (Join-Path $SevenZipDir $name) -PathType Leaf)) {
        Fail-Build "preconditions" "(missing $name in $SevenZipDir; see docs/dev-guide.md)"
    }
}
$sevenZipExe = Join-Path $SevenZipDir "7z.exe"
if (-not (Test-X64Program $sevenZipExe)) { Fail-Build "preconditions" "(7z.exe is not 64-bit; see docs/dev-guide.md)" }
$sevenZipVersion = (Get-Item $sevenZipExe).VersionInfo.ProductVersion
if (-not $sevenZipVersion) { $sevenZipVersion = "unknown" }

# 2. Clean and build
Write-Host "== clean"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $appDir, $work, $prereqDir
Write-Host "== icon"
& $py scripts\make_app_icon.py --out build\icon\DocSearch.ico
if ($LASTEXITCODE -ne 0) { Fail-Build "icon" "(exit $LASTEXITCODE)" }
Write-Host "== pyinstaller ($TessdataModel)"
$env:DOCSEARCH_TESSDATA_MODEL = $TessdataModel
$env:DOCSEARCH_TESSDATA_DIR = $TessdataDir
$env:DOCSEARCH_TESSERACT_DIR = $TesseractDir
$env:DOCSEARCH_SEVENZIP_DIR = $SevenZipDir
& $py -m PyInstaller --noconfirm --clean --workpath $work --distpath dist build\docsearch.spec
if ($LASTEXITCODE -ne 0) { Fail-Build "pyinstaller" "(exit $LASTEXITCODE)" }
if (-not (Test-Path $gui) -or -not (Test-Path $cli)) { Fail-Build "pyinstaller" "(programs missing)" }
New-Item -ItemType Directory -Force $prereqDir | Out-Null
Copy-Item $SumatraInstaller $sumatraCopy

# 3. Copy the licence files next to the programs (the notices are generated from the build)
Write-Host "== licence files"
& $py scripts/gen_notices.py --out (Join-Path $appDir "THIRD_PARTY_NOTICES.md") `
    --texts-out (Join-Path $appDir "licenses") --tesseract-exe $tesseractExe `
    --sumatra-version $sumatraVersion --sevenzip-version $sevenZipVersion
if ($LASTEXITCODE -ne 0) { Fail-Build "licence files" "(gen_notices exit $LASTEXITCODE)" }
Copy-Item LICENSE (Join-Path $appDir "LICENSE")
Copy-Item -Path "licenses\*.txt" -Destination (Join-Path $appDir "licenses")
New-Item -ItemType Directory -Force (Join-Path $appDir "licenses") | Out-Null
Copy-Item (Join-Path $SevenZipDir "License.txt") (Join-Path $appDir "licenses\7-Zip-License.txt")

Get-SizeReport

# 4. Static checks on the output: bundled resources present, forbidden parts absent.
# _socket.pyd is not forbidden: the standard library's multiprocessing (the OCR and indexer
# worker processes) imports socket, so the file is needed. The app opens no network connection
# (tests/test_bans.py).
Write-Host "== bundle contents"
$internal = Join-Path $appDir "_internal\docsearch"
$required = @(
    "tessdata\fast\vie.traineddata", "tessdata\fast\eng.traineddata",
    "tessdata\fast\osd.traineddata", "tesseract\tesseract.exe", "gui\i18n\en.toml",
    "gui\i18n\vi.toml", "index\migrations\0001_initial.sql",
    "tools\7zip\7z.exe", "tools\7zip\7z.dll"
)
foreach ($item in $required) {
    if (-not (Test-Path (Join-Path $internal $item))) { Fail-Build "bundle contents" "(missing $item)" }
}
foreach ($item in @("APACHE-2.0.txt", "AGPL-3.0.txt", "LGPL-3.0.txt", "GPL-3.0.txt", "7-Zip-License.txt")) {
    if (-not (Test-Path (Join-Path $appDir "licenses\$item"))) { Fail-Build "bundle contents" "(missing licences\$item)" }
}
if (-not (Test-Path $sumatraCopy -PathType Leaf)) { Fail-Build "bundle contents" "(missing prereq\SumatraPDF-install.exe)" }
$sumatraInApp = Get-ChildItem -Path $appDir -Recurse -Filter "SumatraPDF*"
if ($sumatraInApp) { Fail-Build "bundle contents" "(SumatraPDF inside the app folder: $($sumatraInApp.Name -join ', '))" }
$forbidden = Get-ChildItem -Path $appDir -Recurse -File | Where-Object {
    $_.Name -match "QtWebEngine|testkit|^tests?\b"
}
if ($forbidden) { Fail-Build "bundle contents" "(forbidden files: $($forbidden.Name -join ', '))" }

# 5. Smoke checks (no Python on the PATH)
Write-Host "== smoke: --help"
$result = Invoke-Packaged $cli @("--help")
if ($result.Code -ne 0) { Fail-Build "smoke --help" "(exit $($result.Code))" }
$result = Invoke-Packaged $cli @("search", "--help")
if ($result.Code -ne 0) { Fail-Build "smoke search --help" "(exit $($result.Code))" }

Write-Host "== smoke: mcp serve answers initialize"
$mcpData = [System.IO.Path]::GetFullPath((Join-Path $work "smoke-mcp-data"))
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $mcpData
& $py build\smoke_mcp.py (Resolve-Path $cli).Path $mcpData
if ($LASTEXITCODE -ne 0) { Fail-Build "smoke mcp" "(exit $LASTEXITCODE)" }

Write-Host "== smoke: bundled Tesseract loads the bundled language data"
$bundledTesseract = Join-Path $internal "tesseract\tesseract.exe"
$bundledTessdata = Join-Path $internal "tessdata\$TessdataModel"
$result = Invoke-Packaged $bundledTesseract @("--tessdata-dir", $bundledTessdata, "--list-langs")
if ($result.Code -ne 0) { Fail-Build "smoke tesseract" "(exit $($result.Code))" }
if ($result.Text -notmatch "vie" -or $result.Text -notmatch "eng") {
    Fail-Build "smoke tesseract" "(vie or eng language data not listed)"
}

Write-Host "== smoke: bundled 7-Zip lists the archive formats it needs"
$bundled7z = Join-Path $internal "tools\7zip\7z.exe"
$result = Invoke-Packaged $bundled7z @("i")
if ($result.Code -ne 0) { Fail-Build "smoke 7-zip" "(exit $($result.Code))" }
if ($result.Text -notmatch "Rar" -or $result.Text -notmatch "7z") {
    Fail-Build "smoke 7-zip" "(7z or Rar format not listed)"
}

Write-Host "== smoke: index and search a generated document"
$docs = Join-Path $smokeRoot "docs"
$data = Join-Path $smokeRoot "data"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $smokeRoot
& $py build\smoke_pdf.py $docs
if ($LASTEXITCODE -ne 0) { Fail-Build "smoke data" "(exit $LASTEXITCODE)" }
$env:DOCSEARCH_DATA_DIR = (Resolve-Path -LiteralPath (New-Item -ItemType Directory -Path $data -Force)).Path
try {
    $result = Invoke-Packaged $cli @("index", (Resolve-Path $docs).Path)
    if ($result.Code -ne 0) { Fail-Build "smoke index" "(exit $($result.Code))" }
    $result = Invoke-Packaged $cli @("--json", "search", "quick brown fox")
    if ($result.Code -ne 0) { Fail-Build "smoke search" "(exit $($result.Code))" }
    if ($result.Text -notmatch "smoke-sample") { Fail-Build "smoke search" "(the generated document was not found)" }

    Write-Host "== smoke: desktop program --smoke (limit $smokeLimitSeconds s)"
    $savedPath = $env:PATH
    try {
        $env:PATH = (($env:PATH -split ";") | Where-Object { $_ -and ($_ -notmatch "\.venv") }) -join ";"
        Remove-Item Env:\PYTHONHOME -ErrorAction SilentlyContinue
        Remove-Item Env:\PYTHONPATH -ErrorAction SilentlyContinue
        $process = Start-Process -FilePath (Resolve-Path $gui) -ArgumentList "--smoke" -PassThru -WindowStyle Hidden
    }
    finally {
        $env:PATH = $savedPath
    }
    if (-not $process.WaitForExit($smokeLimitSeconds * 1000)) {
        $process.Kill()
        Fail-Build "smoke --smoke" "(did not exit within $smokeLimitSeconds s)"
    }
    if ($process.ExitCode -ne 0) { Fail-Build "smoke --smoke" "(exit $($process.ExitCode))" }
}
finally {
    Remove-Item Env:\DOCSEARCH_DATA_DIR -ErrorAction SilentlyContinue
}

Write-Host "BUILD OK"
exit 0
