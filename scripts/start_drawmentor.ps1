param(
    [int]$Port = 8011,
    [string]$BindHost = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment not found at $VenvPython"
}

Write-Host "[drawMentor] Running Alembic migrations..."
& $VenvPython -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    throw "Alembic upgrade failed with exit code $LASTEXITCODE"
}

Write-Host "[drawMentor] Starting uvicorn on http://${BindHost}:${Port} ..."
& $VenvPython -m uvicorn drawmentor.main:app --host $BindHost --port $Port --proxy-headers
