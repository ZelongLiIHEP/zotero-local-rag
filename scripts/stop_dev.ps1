$ErrorActionPreference = "SilentlyContinue"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ids = @()
foreach ($pidFile in @((Join-Path $ProjectRoot "data\logs\backend-only-pid.txt"), (Join-Path $ProjectRoot "data\logs\dev-pids.txt"))) {
  if (Test-Path $pidFile) {
    $content = Get-Content -Raw -LiteralPath $pidFile
    $ids += [regex]::Matches($content, '\d+') | ForEach-Object { [int]$_.Value }
  }
}
$VenvRoot = Join-Path $ProjectRoot ".venv"
$FrontendRoot = Join-Path $ProjectRoot "frontend"
$projectProcesses = Get-Process | Where-Object {
  ($_.ProcessName -eq 'python' -and $_.Path -and $_.Path.StartsWith($VenvRoot, [System.StringComparison]::OrdinalIgnoreCase)) -or
  ($_.ProcessName -eq 'esbuild' -and $_.Path -and $_.Path.StartsWith($FrontendRoot, [System.StringComparison]::OrdinalIgnoreCase))
}
$ids += $projectProcesses.Id
foreach ($id in ($ids | Sort-Object -Unique)) {
  Stop-Process -Id $id -Force
  Write-Host "Stopped PID $id"
}
