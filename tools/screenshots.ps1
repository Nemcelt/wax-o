<#
  Opens the test map made by tools\test-load.ps1 in Factorio with graphics,
  lets the self-test mod take pictures of Wax-O (day, night, wide view),
  then closes Factorio and copies them to tools\build\screenshots\.
  Run tools\test-load.ps1 first (it makes the map). Close Factorio first.
#>
param(
  [string]$FactorioExe = "C:\Program Files (x86)\Steam\steamapps\common\Factorio\bin\x64\factorio.exe",
  [int]$TimeoutSeconds = 180
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$testRoot = Join-Path $env:LOCALAPPDATA "wax-o-test"
$output = Join-Path $testRoot "write-data\script-output"
$names = "wax-o-day.png", "wax-o-night.png", "wax-o-wide.png", "wax-o-bench.png", "wax-o-walls.png", "magneta-day.png", "magneta-night.png"
foreach ($name in $names) { Remove-Item (Join-Path $output $name) -ErrorAction SilentlyContinue }

$allArgs = @("--config", "`"$(Join-Path $testRoot 'config.ini')`"", "--mod-directory", "`"$(Join-Path $testRoot 'mods')`"",
             "--load-game", "`"$(Join-Path $testRoot 'test-map.zip')`"", "--disable-audio")
$process = Start-Process -FilePath $FactorioExe -ArgumentList $allArgs -PassThru
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Seconds 2
  $done = @($names | Where-Object { Test-Path (Join-Path $output $_) }).Count -eq $names.Count
  if ($done) { Start-Sleep -Seconds 3; break }
}
# Steam may restart the game in a new process: stop every instance of this folder.
Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name = 'factorio.exe'" |
  Where-Object { $_.CommandLine -like "*wax-o-test*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
$target = Join-Path $repo "tools\build\screenshots"
New-Item -ItemType Directory -Force $target | Out-Null
$found = 0
foreach ($name in $names) {
  $file = Join-Path $output $name
  if (Test-Path $file) { Copy-Item $file $target -Force; $found++ }
}
Write-Host "$found of $($names.Count) screenshots in $target"
