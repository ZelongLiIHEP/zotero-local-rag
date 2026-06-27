$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

$env:PYTHONDONTWRITEBYTECODE = "1"
& $Python -c "from pathlib import Path; [compile(path.read_text(encoding='utf-8-sig'), str(path), 'exec') for path in Path('backend').rglob('*.py')]"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Python -m unittest discover -s backend/tests -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
