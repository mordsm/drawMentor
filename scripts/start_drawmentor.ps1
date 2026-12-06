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

Write-Host "[drawMentor] Ensuring database schema and Alembic state..."
& $VenvPython -c "import sqlite3, os; from drawmentor.db.session import init_db; init_db(); db='drawmentor.db'; c=sqlite3.connect(db); tbls={r[0] for r in c.execute('SELECT name FROM sqlite_master WHERE type=?', ('table',))}; print('NEEDS_STAMP' if ('students' in tbls and 'alembic_version' not in tbls) else 'RUN_UPGRADE')" | ForEach-Object {
    if ($_ -eq "NEEDS_STAMP") {
        & $VenvPython -m alembic stamp head
    } elseif ($_ -eq "RUN_UPGRADE") {
        & $VenvPython -m alembic upgrade head
    }
}
if ($LASTEXITCODE -ne 0) {
    throw "Database schema initialization failed with exit code $LASTEXITCODE"
}

Write-Host "[drawMentor] Starting uvicorn on http://${BindHost}:${Port} ..."
& $VenvPython -m uvicorn drawmentor.main:app --host $BindHost --port $Port --proxy-headers
