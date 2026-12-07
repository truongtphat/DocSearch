<#
Download every build input listed in build/build-inputs.json (D-075) and check its SHA-256.

This is the only build script that goes online. It is used on GitHub (M10-T02) and on a developer
PC; the app never uses it and build.ps1 / installer.ps1 stay offline. Each input is downloaded to
<Dest>\downloads, its SHA-256 is compared with the pinned value, and only then it is copied or
extracted to its target under <Dest>. A file whose hash differs is deleted and never used; the
script prints "FETCH FAILED at: <input>" and exits 1. A download with the right hash is kept.
Tools are installed only with -Install (CI). Exit 0 and "FETCH OK" when every input is in place.

Usage (from the project root):
  powershell -ExecutionPolicy Bypass -File scripts/fetch_build_inputs.ps1 -Dest <empty folder>
  powershell -ExecutionPolicy Bypass -File scripts/fetch_build_inputs.ps1 -Dest <folder> -Install
#>
param(
    [Parameter(Mandatory = $true)] [string]$Dest,
    [string]$Manifest = "build\build-inputs.json",
    [switch]$Install
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$requiredKeys = @("name", "version", "kind", "url", "sha256", "target")
$allowedKinds = @("file", "msi-extract", "nsis-install", "inno-install")

function Fail-Fetch([string]$name, [string]$detail) {
    Write-Host "FETCH FAILED at: $name $detail"
    if ($env:GITHUB_ACTIONS -eq "true") {
        # A workflow annotation is shown on the run page, also to readers who are not signed in.
        Write-Host "::error title=FETCH FAILED::$name $detail"
    }
    exit 1
}

# Any unexpected error ends the script the same way, with its message, instead of a bare exit 1.
trap {
    Fail-Fetch "unexpected" "($($_.Exception.Message) at line $($_.InvocationInfo.ScriptLineNumber))"
}

$downloadAttempts = 3

function Get-FileSha256([string]$path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
}

function Get-TargetPath([string]$root, [string]$target) {
    return Join-Path $root ($target -replace "/", "\")
}

function Test-EntryFields($entry) {
    $keys = @($entry.PSObject.Properties.Name)
    $missing = @($requiredKeys | Where-Object { $keys -notcontains $_ })
    if ($missing.Count -gt 0) {
        Fail-Fetch "manifest" "(entry is missing: $($missing -join ', '))"
    }
    $name = [string]$entry.name
    if ($entry.url -notlike "https://*") {
        Fail-Fetch "manifest" "(url of $name must start with https://)"
    }
    if ($entry.sha256 -notmatch "^[0-9a-fA-F]{64}$") {
        Fail-Fetch "manifest" "(sha256 of $name must be 64 hex digits)"
    }
    if ($allowedKinds -notcontains $entry.kind) {
        Fail-Fetch "manifest" "(kind of $name must be one of: $($allowedKinds -join ', '))"
    }
}

function Read-Manifest([string]$path) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        Fail-Fetch "manifest" "(file not found: $path)"
    }
    try {
        $data = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        Fail-Fetch "manifest" "(not valid JSON: $($_.Exception.Message))"
    }
    if ($data.PSObject.Properties.Name -notcontains "inputs") {
        Fail-Fetch "manifest" "(no inputs list)"
    }
    $entries = @($data.inputs)
    $names = @()
    foreach ($entry in $entries) {
        Test-EntryFields $entry
        if ($names -contains $entry.name) {
            Fail-Fetch "manifest" "(duplicate name: $($entry.name))"
        }
        $names += $entry.name
    }
    return $entries
}

function Save-Download([string]$name, [string]$url, [string]$part) {
    if (Test-Path -LiteralPath $part) {
        Remove-Item -LiteralPath $part -Force
    }
    for ($attempt = 1; $attempt -le $downloadAttempts; $attempt++) {
        try {
            Invoke-WebRequest -Uri $url -OutFile $part -UseBasicParsing
            return
        } catch {
            Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
            $message = $_.Exception.Message
            Write-Host "download attempt $attempt of $downloadAttempts failed: $name ($message)"
            if ($attempt -lt $downloadAttempts) { Start-Sleep -Seconds (5 * $attempt) }
        }
    }
    Fail-Fetch $name "(download failed after $downloadAttempts attempts: $message)"
}

# Returns the path of a verified copy of the input in <root>\downloads.
function Get-VerifiedDownload($entry, [string]$downloads) {
    $name = [string]$entry.name
    $expected = ([string]$entry.sha256).ToLowerInvariant()
    $fileName = [System.IO.Path]::GetFileName(([System.Uri]$entry.url).AbsolutePath)
    $final = Join-Path $downloads $fileName
    if ((Test-Path -LiteralPath $final -PathType Leaf) -and ((Get-FileSha256 $final) -eq $expected)) {
        Write-Host "cached: $name"
        return $final
    }
    $part = "$final.part"
    Save-Download $name $entry.url $part
    $got = Get-FileSha256 $part
    if ($got -ne $expected) {
        Remove-Item -LiteralPath $part -Force
        Fail-Fetch $name "(SHA-256 mismatch: expected $expected, got $got)"
    }
    Move-Item -LiteralPath $part -Destination $final -Force
    Write-Host "downloaded: $name"
    return $final
}

function Copy-PlainFile($entry, [string]$file, [string]$root) {
    $target = Get-TargetPath $root $entry.target
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
    Copy-Item -LiteralPath $file -Destination $target -Force
}

function Expand-SevenZipMsi($entry, [string]$msi, [string]$root) {
    $name = [string]$entry.name
    $tmp = Join-Path $root "work\$name"
    if (Test-Path -LiteralPath $tmp) {
        Remove-Item -LiteralPath $tmp -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $msiArgs = @("/a", "`"$msi`"", "/qn", "TARGETDIR=`"$tmp`"")
    $proc = Start-Process -FilePath "msiexec.exe" -ArgumentList $msiArgs -Wait -PassThru
    if ($proc.ExitCode -ne 0) {
        Fail-Fetch $name "(msiexec /a exit code $($proc.ExitCode))"
    }
    $out = Get-TargetPath $root $entry.target
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    foreach ($fileName in @("7z.exe", "7z.dll", "License.txt")) {
        $found = Get-ChildItem -LiteralPath $tmp -Recurse -File -Filter $fileName | Select-Object -First 1
        if ($null -eq $found) {
            Fail-Fetch $name "(not found in the MSI: $fileName)"
        }
        Copy-Item -LiteralPath $found.FullName -Destination (Join-Path $out $fileName) -Force
    }
}

function Invoke-SilentInstaller([string]$name, [string]$exe, [string[]]$installArgs, [string]$dir) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $proc = Start-Process -FilePath $exe -ArgumentList $installArgs -Wait -PassThru
    # Some silent installers return a non-zero code although they installed; the caller checks
    # that the program file is really there, and reports this code when it is not.
    Write-Host "installer exit code $($proc.ExitCode): $name"
    return $proc.ExitCode
}

function Install-Tesseract($entry, [string]$installer, [string]$root) {
    $name = [string]$entry.name
    $dir = Get-TargetPath $root $entry.target
    # NSIS takes /D= last and unquoted.
    $code = Invoke-SilentInstaller $name $installer @("/S", "/D=$dir") $dir
    # The installer may ignore /D (default folder) or finish in a second process after it
    # returns: wait for tesseract.exe in the target, the default folder or the registered folder.
    $found = $null
    for ($second = 0; $second -lt 120 -and -not $found; $second += 5) {
        $found = Find-InstalledTesseract $dir
        if (-not $found) { Start-Sleep -Seconds 5 }
    }
    if (-not $found) {
        Fail-Fetch $name "(tesseract.exe not found in $dir, the default folder or the registry after install; installer exit code $code)"
    }
    # Windows PowerShell 5.1 turns a native program's stderr into an error under "Stop".
    $ErrorActionPreference = "Continue"
    $version = (& (Join-Path $found "tesseract.exe") --version 2>&1 | Select-Object -First 1) -join ""
    $ErrorActionPreference = "Stop"
    if ($version -notlike "*$($entry.version)*") {
        Fail-Fetch $name "(found Tesseract in $found but it reports '$version', not $($entry.version))"
    }
    if ($found -ne $dir) {
        Write-Host "Tesseract installed in $found; copying it to $dir"
        Copy-Item -Path (Join-Path $found "*") -Destination $dir -Recurse -Force
    }
    if (-not (Test-Path -LiteralPath (Join-Path $dir "tesseract.exe") -PathType Leaf)) {
        Fail-Fetch $name "(tesseract.exe not found in $dir after copying)"
    }
}

# The folder that holds tesseract.exe: the requested one, Program Files, or the registered one.
function Find-InstalledTesseract([string]$dir) {
    $candidates = @($dir, (Join-Path $env:ProgramFiles "Tesseract-OCR"))
    foreach ($key in @("HKLM:\SOFTWARE\Tesseract-OCR", "HKCU:\SOFTWARE\Tesseract-OCR")) {
        $item = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($item -and ($item.PSObject.Properties.Name -contains "InstallDir")) {
            $candidates += [string]$item.InstallDir
        }
    }
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath (Join-Path $candidate "tesseract.exe") -PathType Leaf)) {
            return $candidate
        }
    }
    return $null
}

function Install-InnoSetup($entry, [string]$installer, [string]$root) {
    $name = [string]$entry.name
    $dir = Get-TargetPath $root $entry.target
    $innoArgs = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", "/DIR=`"$dir`"")
    $code = Invoke-SilentInstaller $name $installer $innoArgs $dir
    if (-not (Test-Path -LiteralPath (Join-Path $dir "ISCC.exe") -PathType Leaf)) {
        Fail-Fetch $name "(ISCC.exe not found in $dir after install; installer exit code $code)"
    }
    $env:PATH = "$dir;$env:PATH"
    if ($env:GITHUB_PATH) {
        # Later workflow steps read this file; write it without a byte-order mark.
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::AppendAllText($env:GITHUB_PATH, "$dir`n", $utf8)
    }
}

function Invoke-Input($entry, [string]$root, [string]$downloads) {
    $name = [string]$entry.name
    Write-Host "== $name ($($entry.kind) $($entry.version))"
    $file = Get-VerifiedDownload $entry $downloads
    switch ([string]$entry.kind) {
        "file" { Copy-PlainFile $entry $file $root }
        "msi-extract" { Expand-SevenZipMsi $entry $file $root }
        "nsis-install" {
            if ($Install) { Install-Tesseract $entry $file $root }
            else { Write-Host "skipped (use -Install): $name" }
        }
        "inno-install" {
            if ($Install) { Install-InnoSetup $entry $file $root }
            else { Write-Host "skipped (use -Install): $name" }
        }
    }
}

function Write-BuildArguments([string]$root) {
    Write-Host "FETCH OK"
    Write-Host "build arguments:"
    Write-Host "  -TessdataDir $root\tessdata_fast -SevenZipDir $root\7zip -SumatraInstaller $root\sumatra\SumatraPDF-install.exe"
    if ($Install) {
        Write-Host "  -TesseractDir $root\tesseract"
    }
}

$root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dest)
$downloads = Join-Path $root "downloads"
New-Item -ItemType Directory -Force -Path $downloads | Out-Null
$entries = Read-Manifest $Manifest
foreach ($entry in $entries) {
    Invoke-Input $entry $root $downloads
}
Write-BuildArguments $root
exit 0
