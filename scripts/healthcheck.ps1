[CmdletBinding()]
param(
    [ValidateRange(1, 65535)] [int]$Port = 8765
)

$ErrorActionPreference = "Stop"

$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

$Runtime = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Runtime)) {
    Write-Host "Runtime: MISSING"
    exit 1
}

& $Runtime -m pip check

if ($LASTEXITCODE -ne 0) {
    exit 1
}

& $Runtime -m compileall -q updatepilot

if ($LASTEXITCODE -ne 0) {
    exit 1
}

Write-Host "Python runtime: PASS"

try {
    $response = Invoke-RestMethod `
        -Uri "http://127.0.0.1:$Port/api/health" `
        -TimeoutSec 3

    if ($response.status -eq "ok") {
        Write-Host "Application server: ONLINE"
    }
    else {
        Write-Host "Application server: UNEXPECTED RESPONSE"
    }
}
catch {
    Write-Host "Application server: OFFLINE"
}

try {
    $null = Invoke-RestMethod `
        -Uri "http://127.0.0.1:11434/api/tags" `
        -TimeoutSec 3

    Write-Host "Ollama: ONLINE"
}
catch {
    Write-Host "Ollama: OFFLINE"
}

Write-Host "Healthcheck completed."
