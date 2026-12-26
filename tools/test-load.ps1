<#
  Loads Wax-O in an isolated Factorio instance and checks for errors.

  Uses its own config, mods and write folders under %LOCALAPPDATA%\wax-o-test,
  so it never touches your settings, mod list or saves. Close Factorio first.

  1. Dumps the prototype data (data stage) and checks every graphics file exists.
  2. Creates a new map (control stage); the self-test mod (tools\selftest)
     checks the Wax-O surface and builds a melter feeding a pouring line.
  3. Runs that map for 600 ticks and checks that a candle was poured.

  Usage: powershell -ExecutionPolicy Bypass -File tools\test-load.ps1 [-WithDuo]
    -WithDuo  kept for old commands: Duo Stars (from ..\duo-stars) is always loaded,
              since Wax-O requires it.
    -WithQol also loads ..\duo-stars-qol (field repair needs its turret).
    -CoreOnly tests a copy without the modules (prototypes\<module>.lua...).
    -Modules bees,coast tests a copy with only these modules.
#>
param(
  [switch]$WithDuo,
  [switch]$CoreOnly,
  [switch]$WithQol,
  [string[]]$Modules,
  [string]$FactorioExe = "C:\Program Files (x86)\Steam\steamapps\common\Factorio\bin\x64\factorio.exe"
)

$ErrorActionPreference = "Stop"
$WithDuo = $true  # Wax-O requires Duo Stars

$repo = Split-Path -Parent $PSScriptRoot
$testRoot = Join-Path $env:LOCALAPPDATA $(if ($WithQol) { "wax-o-test-qol" } else { "wax-o-test" })
$modsDir = Join-Path $testRoot "mods"
$writeDir = Join-Path $testRoot "write-data"
$configPath = Join-Path $testRoot "config.ini"
$logPath = Join-Path $writeDir "factorio-current.log"
New-Item -ItemType Directory -Force $modsDir, $writeDir, (Join-Path $repo ".test") | Out-Null

function Link([string]$Name, [string]$Target) {
  $link = Join-Path $modsDir $Name
  if (Test-Path $link) {
    $item = Get-Item $link
    if ($item.Target -ne $Target -and "$($item.Target)" -ne $Target) { $item.Delete() }
  }
  if (-not (Test-Path $link)) { New-Item -ItemType Junction -Path $link -Target $Target | Out-Null }
}
$allModules = "bees", "coast", "workshop", "logistics", "departure", "magneta", "magneta_enemies", "magneta_logistics", "magneta_grid", "lostwax", "magneta_field", "twin", "exchange", "shuttle"
$Modules = @($Modules | ForEach-Object { $_ -split "," } | Where-Object { $_ })
if ($Modules.Count -eq 0) { $Modules = $null }
if ($CoreOnly -or $Modules) {
  # a copy of the mod without the other modules (tools\CONTRACT.md)
  $excluded = @($allModules | Where-Object { $Modules -notcontains $_ })
  $files = @()
  foreach ($m in $excluded) { $files += "$m.lua", "sprites_$m.lua", "$m.cfg" }
  $core = Join-Path (Join-Path (Join-Path $repo "tools") "build") "core-copy"
  if (Test-Path $core) { Remove-Item -Recurse -Force $core }
  $robo = @($repo, $core, "/E", "/XD", ".git", "tools", "/NFL", "/NDL", "/NJH", "/NJS")
  if ($files) { $robo += @("/XF") + $files }
  robocopy @robo | Out-Null
  Link "wax-o" $core
  Write-Host ("Modules: " + $(if ($Modules) { $Modules -join ", " } else { "none" }))
} else {
  Link "wax-o" $repo
}
Link "wax-o-selftest" (Join-Path $repo "tools\selftest")
$duo = Join-Path (Split-Path -Parent $repo) "duo-stars"
if ($WithDuo) { Link "duo-stars" $duo }
if ($WithQol) { Link "duo-stars-qol" (Join-Path (Split-Path -Parent $repo) "duo-stars-qol") }

@"
[path]
read-data=__PATH__executable__/../../data
write-data=$($writeDir -replace '\\', '/')
"@ | Set-Content -Encoding ascii $configPath

$mods = @("base", "elevated-rails", "quality", "recycler", "space-age", "wax-o", "wax-o-selftest")
$list = @($mods | ForEach-Object { @{ name = $_; enabled = $true } })
$list += @{ name = "duo-stars"; enabled = [bool]$WithDuo }
if ($WithQol) { $list += @{ name = "duo-stars-qol"; enabled = $true } }
@{ mods = $list } | ConvertTo-Json -Depth 3 | Set-Content -Encoding ascii (Join-Path $modsDir "mod-list.json")
Write-Host ("Mods: Wax-O" + $(if ($WithDuo) { " + Duo Stars" } else { " alone" }) + $(if ($WithQol) { " + Quality of Life" }))

function Invoke-Factorio([string[]]$FactorioArgs, [string]$Step) {
  $allArgs = @("--config", "`"$configPath`"", "--mod-directory", "`"$modsDir`"") + $FactorioArgs
  $process = Start-Process -FilePath $FactorioExe -ArgumentList $allArgs -Wait -PassThru -WindowStyle Hidden
  $errors = Select-String -Path $logPath -Pattern "Error|Failed to load mods" -ErrorAction SilentlyContinue
  if ($process.ExitCode -ne 0 -or $errors) {
    Write-Host "FAILED: $Step (exit code $($process.ExitCode))" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host $_.Line }
    Write-Host "Full log: $logPath"
    exit 1
  }
  Write-Host "OK: $Step" -ForegroundColor Green
}

Invoke-Factorio @("--dump-data") "data stage (dump-data)"
$dumpPath = Join-Path $repo ".test\data-raw-dump$(if ($WithQol) { "-qol" }).json"
Copy-Item (Join-Path $writeDir "script-output\data-raw-dump.json") $dumpPath -Force
$missing = Select-String -Path $dumpPath -Pattern '__wax-o__/([^"]+)' -AllMatches |
  ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique |
  Where-Object { -not (Test-Path (Join-Path $repo $_)) }
if ($missing) {
  Write-Host "FAILED: $(@($missing).Count) graphics files missing (run python tools\make_graphics.py), first: $(@($missing)[0])" -ForegroundColor Red
  exit 1
}
Write-Host "OK: every mod file exists" -ForegroundColor Green

# Every name the game shows must be translated (no "Unknown key").
$localeReport = & python (Join-Path $PSScriptRoot "check_locale.py") $dumpPath
if ($LASTEXITCODE -ne 0) {
  Write-Host "FAILED: missing translations" -ForegroundColor Red
  $localeReport | ForEach-Object { Write-Host "  $_" }
  exit 1
}
Write-Host "OK: every name is translated (fr, en)" -ForegroundColor Green

$map = Join-Path $testRoot "test-map.zip"
foreach ($report in "wax-o-selftest.txt", "wax-o-selftest-runtime.txt") {
  Remove-Item (Join-Path $writeDir "script-output\$report") -ErrorAction SilentlyContinue
}
Invoke-Factorio @("--create", "`"$map`"", "--map-gen-seed", "123456") "control stage (new map)"
Invoke-Factorio @("--benchmark", "`"$map`"", "--benchmark-ticks", "600", "--disable-audio") "runtime (600 ticks)"

$failed = $false
foreach ($report in "wax-o-selftest.txt", "wax-o-selftest-runtime.txt") {
  $lines = Get-Content (Join-Path $writeDir "script-output\$report") -ErrorAction SilentlyContinue
  if (-not $lines) { Write-Host "FAILED: $report missing" -ForegroundColor Red; $failed = $true; continue }
  $lines | ForEach-Object { Write-Host "  $_" }
  if ($lines | Where-Object { $_ -like "FAIL*" }) { $failed = $true }
}
if ($failed) { Write-Host "FAILED: self-test" -ForegroundColor Red; exit 1 }
Write-Host "All checks passed" -ForegroundColor Green
