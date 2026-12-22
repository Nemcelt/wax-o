<#
  Builds the mod zip: dist\wax-o_<version>.zip, containing a single
  "wax-o_<version>" folder with only what the game needs (info.json,
  changelog, thumbnail, the .lua files at the root, graphics, locale, migrations,
  prototypes, scripts). Tools, docs, tests, art sources and build outputs are
  left out.

  Then checks that every "__wax-o__/..." path of the last prototype dump
  (.test\data-raw-dump.json, written by tools\test-load.ps1) is in the zip.
  Run tools\test-load.ps1 first for an up-to-date dump.

  Usage: powershell -ExecutionPolicy Bypass -File tools\package.ps1
#>
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repo = Split-Path -Parent $PSScriptRoot
$info = Get-Content (Join-Path $repo "info.json") -Raw | ConvertFrom-Json
$folder = "$($info.name)_$($info.version)"
$dist = Join-Path $repo "dist"
$zipPath = Join-Path $dist "$folder.zip"

New-Item -ItemType Directory -Force $dist | Out-Null
Remove-Item $zipPath -ErrorAction SilentlyContinue

# What the game reads: these root files, the root .lua files and these folders.
$rootFiles = @("info.json", "changelog.txt", "thumbnail.png", "LICENSE", "CREDITS.md")
$folders = @("graphics", "locale", "migrations", "prototypes", "scripts", "sound")
$skippedNames = @("Thumbs.db", "desktop.ini", ".gitignore", ".gitattributes")
$skippedExtensions = @(".py", ".pyc", ".blend", ".blend1", ".psd", ".kra", ".xcf", ".md")

$files = @()
foreach ($name in $rootFiles) {
  $path = Join-Path $repo $name
  if (-not (Test-Path $path)) { throw "Missing $name" }
  $files += Get-Item $path
}
$files += Get-ChildItem $repo -File -Filter "*.lua"
foreach ($name in $folders) {
  $path = Join-Path $repo $name
  if (Test-Path $path) {
    $files += Get-ChildItem $path -Recurse -File | Where-Object {
      $_.Name -notin $skippedNames -and $_.Extension -notin $skippedExtensions -and
      $_.FullName -notmatch "\\(__pycache__|art-sources|build)\\"
    }
  }
}

# Entries must use "/" separators: Windows PowerShell's Compress-Archive writes
# "\", which Factorio rejects.
$entries = New-Object "System.Collections.Generic.HashSet[string]" ([StringComparer]::Ordinal)
$zip = [System.IO.Compression.ZipFile]::Open($zipPath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
  foreach ($file in $files) {
    $relative = $file.FullName.Substring($repo.Length + 1).Replace("\", "/")
    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, "$folder/$relative",
      [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
    $entries.Add($relative) | Out-Null
  }
} finally {
  $zip.Dispose()
}
$size = (Get-Item $zipPath).Length / 1MB
Write-Host ("Built $zipPath ($($files.Count) files, {0:N1} MB)" -f $size)

# Every file the prototypes point to must be in the zip (same case: zips are case-sensitive).
$dumpPath = Join-Path $repo ".test\data-raw-dump.json"
if (-not (Test-Path $dumpPath)) {
  Write-Host "No prototype dump: run tools\test-load.ps1 to check the paths" -ForegroundColor Yellow
  exit 0
}
$age = (Get-Date) - (Get-Item $dumpPath).LastWriteTime
$paths = Select-String -Path $dumpPath -Pattern '__wax-o__/([^"]+)' -AllMatches |
  ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
$missing = @($paths | Where-Object { -not $entries.Contains($_) })
if ($missing.Count -gt 0) {
  Write-Host "FAILED: $($missing.Count) of $(@($paths).Count) files of the dump are not in the zip, first:" -ForegroundColor Red
  $missing | Select-Object -First 10 | ForEach-Object { Write-Host "  $_" }
  exit 1
}
Write-Host ("OK: the $(@($paths).Count) files of the dump are in the zip (dump from {0:N0} h ago)" -f $age.TotalHours) -ForegroundColor Green
