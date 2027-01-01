# Single entry point. Usage: .\build.ps1 [install|run|test]
param([string]$Task = "run")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (Test-Path .env) {
  Get-Content .env | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim())
  }
}

switch ($Task) {
  "install" { python -m pip install -r requirements.txt }
  "run"     { python -m uvicorn app.main:app --reload --port 8000 }
  "test"    { python -m pytest -v }
  default   { Write-Host "Usage: .\build.ps1 [install|run|test]"; exit 1 }
}
