$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $ProjectRoot

New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot "data\logs") | Out-Null

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
  Write-Error "Python virtual environment not found. Run: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

$existing = Get-Process | Where-Object {
  $_.ProcessName -eq 'python' -and $_.Path -and $_.Path.StartsWith((Join-Path $ProjectRoot ".venv"), [System.StringComparison]::OrdinalIgnoreCase)
}
if ($existing) {
  Write-Host "Backend already appears to be running: $($existing.Id -join ', ')"
  Write-Host "Open http://127.0.0.1:8000"
  exit 0
}

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = (Resolve-Path $VenvPython).Path
$psi.Arguments = '-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000'
$psi.WorkingDirectory = $ProjectRoot
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
if (-not $psi.EnvironmentVariables['HOME'] -and $psi.EnvironmentVariables['USERPROFILE']) {
  $psi.EnvironmentVariables['HOME'] = $psi.EnvironmentVariables['USERPROFILE']
}
$existingNoProxy = $psi.EnvironmentVariables['NO_PROXY']
if ($existingNoProxy) {
  $psi.EnvironmentVariables['NO_PROXY'] = "127.0.0.1,localhost,$existingNoProxy"
} else {
  $psi.EnvironmentVariables['NO_PROXY'] = '127.0.0.1,localhost'
}
$psi.EnvironmentVariables['no_proxy'] = $psi.EnvironmentVariables['NO_PROXY']
$proc = [System.Diagnostics.Process]::Start($psi)
$proc.Id | Set-Content -LiteralPath (Join-Path $ProjectRoot "data\logs\backend-only-pid.txt")
Write-Host "Backend PID: $($proc.Id)"
Write-Host "Open http://127.0.0.1:8000"
