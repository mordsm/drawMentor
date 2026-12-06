param(
    [int]$Port = 8011,
    [switch]$Restart
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Logs = Join-Path $Root "logs"
$OutLog = Join-Path $Logs "drawmentor.out.log"
$ErrLog = Join-Path $Logs "drawmentor.err.log"
$HealthUrl = "http://127.0.0.1:$Port/health"
$AppUrl = "http://127.0.0.1:$Port/"

New-Item -ItemType Directory -Force -Path $Logs | Out-Null

function Test-UrlOk {
    param([string]$Url)
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        return ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300)
    }
    catch {
        return $false
    }
}

function Wait-UrlOk {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 20
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-UrlOk -Url $Url) {
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Stop-ListenersOnPort {
    param([int]$TargetPort)

    $processIds = Get-NetTCPConnection -LocalPort $TargetPort -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($processId in $processIds) {
        if ($processId -and $processId -ne $PID) {
            Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        }
    }
}

Push-Location $Root
try {
    if ($Restart) {
        Stop-ListenersOnPort -TargetPort $Port
        Start-Sleep -Seconds 1
    }

    if (-not (Test-UrlOk -Url $HealthUrl)) {
        Stop-ListenersOnPort -TargetPort $Port
        Start-Sleep -Milliseconds 500

        $uvicorn = Join-Path $Root ".venv\Scripts\uvicorn.exe"
        if (-not (Test-Path $uvicorn)) {
            throw "Missing .venv. Run: uv --system-certs sync --extra test"
        }

        Start-Process `
            -FilePath $uvicorn `
            -ArgumentList @("drawmentor.main:app", "--host", "0.0.0.0", "--port", "$Port") `
            -WorkingDirectory $Root `
            -RedirectStandardOutput $OutLog `
            -RedirectStandardError $ErrLog `
            -WindowStyle Hidden

        if (-not (Wait-UrlOk -Url $HealthUrl -TimeoutSeconds 25)) {
            throw "drawMentor did not become healthy at $HealthUrl. Check $OutLog and $ErrLog."
        }
    }

    Write-Output "drawMentor is running at $AppUrl"
}
finally {
    Pop-Location
}
