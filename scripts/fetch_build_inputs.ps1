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
    exit 1
}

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
    try {
        Invoke-WebRequest -Uri $url -OutFile $part -UseBasicParsing
    } catch {
        Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
        Fail-Fetch $name "(download failed: $($_.Exception.Message))"
    }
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
    if ($proc.ExitCode -ne 0) {
        Fail-Fetch $name "(installer exit code $($proc.ExitCode))"
    }
}

function Install-Tesseract($entry, [string]$installer, [string]$root) {
    $name = [string]$entry.name
    $dir = Get-TargetPath $root $entry.target
    # NSIS takes /D= last and unquoted.
    Invoke-SilentInstaller $name $installer @("/S", "/D=$dir") $dir
    if (-not (Test-Path -LiteralPath (Join-Path $dir "tesseract.exe") -PathType Leaf)) {
        Fail-Fetch $name "(tesseract.exe not found in $dir after install)"
    }
}

function Install-InnoSetup($entry, [string]$installer, [string]$root) {
    $name = [string]$entry.name
    $dir = Get-TargetPath $root $entry.target
    $innoArgs = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", "/DIR=`"$dir`"")
    Invoke-SilentInstaller $name $installer $innoArgs $dir
    if (-not (Test-Path -LiteralPath (Join-Path $dir "ISCC.exe") -PathType Leaf)) {
        Fail-Fetch $name "(ISCC.exe not found in $dir after install)"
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
