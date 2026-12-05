[CmdletBinding()]
param(
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

# Resolve the Windows system module even when a batch launcher changes PSModulePath.
$SystemUtility = Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1'
Import-Module -Name $SystemUtility -ErrorAction Stop

$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

$Runtime = Join-Path $Root ".venv\Scripts\python.exe"
$Requirements = Join-Path $Root "requirements.lock.txt"
$Port = 8765

$DataDirectory = Join-Path $env:LOCALAPPDATA "UpdatePilotAI"
$LogDirectory = Join-Path $DataDirectory "logs"

New-Item -ItemType Directory -Force `
    -Path $LogDirectory | Out-Null

$LogFile = Join-Path $LogDirectory "bootstrap.log"

function Write-Status {
    param([string]$Message)

    Write-Host $Message

    Add-Content -Path $LogFile -Value (
        "{0} {1}" -f (
            Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        ), $Message
    )
}

function Invoke-Python {
    param(
        [string]$Executable,
        [string[]]$Arguments
    )

    $ErrorActionPreference = "Continue"
    & $Executable @Arguments

    if ($LASTEXITCODE -ne 0) {
        throw "Python operation failed: exit $LASTEXITCODE"
    }
}

function Test-Runtime {
    # In a fresh venv missing imports are expected; use the exit code.
    $ErrorActionPreference = "Continue"
    if (-not (Test-Path $Runtime -PathType Leaf)) {
        return $false
    }

    & $Runtime -c "import fastapi, uvicorn, pydantic" `
        2>$null | Out-Null

    if ($LASTEXITCODE -ne 0) {
        return $false
    }

    & $Runtime -m pip check 2>$null | Out-Null

    return ($LASTEXITCODE -eq 0)
}

function Test-PortAvailable {
    $listener = New-Object System.Net.Sockets.TcpListener(
        [System.Net.IPAddress]::Loopback,
        $Port
    )

    try {
        $listener.Start()
        return $true
    }
    catch {
        return $false
    }
    finally {
        $listener.Stop()
    }
}

function Install-Dependencies {
    Write-Status "Installing pinned Python dependencies."

    Invoke-Python -Executable $Runtime -Arguments @(
        "-m", "pip", "install",
        "--disable-pip-version-check",
        "--retries", "2",
        "--timeout", "30",
        "-r", $Requirements
    )
}

try {
    Clear-Host

    Write-Host ""
    Write-Host "=========================================="
    Write-Host "  STUDIO M360"
    Write-Host "  UPDATEPILOT AI"
    Write-Host "  Local-first software update assistant"
    Write-Host "=========================================="
    Write-Host ""

    Write-Status "Bootstrap started."

    if (-not (Test-Path $Requirements -PathType Leaf)) {
        throw "requirements.lock.txt is missing."
    }

    if (-not (Test-Path (
        Join-Path $Root "updatepilot\server.py"
    ))) {
        throw "Application source files are missing."
    }

    if (-not (Test-Path $Runtime -PathType Leaf)) {
        Write-Status "Creating isolated Python environment."

        $Python = $null
        $Candidates = @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue)

        foreach ($Candidate in $Candidates) {
            if ($Candidate.Source -like '*\Microsoft\WindowsApps\*') {
                continue
            }
            & $Candidate.Source -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,13) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $Python = $Candidate
                break
            }
        }

        if (-not $Python) {
            throw "Install Python 3.13 from python.org and add it to PATH."
        }

        Invoke-Python `
            -Executable $Python.Source `
            -Arguments @("-m", "venv", ".venv")
    }

    $Hash = (
        Get-FileHash $Requirements -Algorithm SHA256
    ).Hash

    $Marker = Join-Path $Root ".venv\requirements.sha256"

    $PreviousHash = if (Test-Path $Marker) {
        (Get-Content $Marker -Raw).Trim()
    }
    else {
        ""
    }

    if (
        -not (Test-Runtime) -or
        $PreviousHash -ne $Hash
    ) {
        Install-Dependencies

        if (-not (Test-Runtime)) {
            throw "Dependency repair unsuccessful."
        }

        Set-Content $Marker $Hash -Encoding ASCII
    }
    else {
        Write-Status "Runtime dependencies: PASS"
    }

    if (Get-Command winget.exe -ErrorAction SilentlyContinue) {
        Write-Status "Windows Package Manager: AVAILABLE"
    }
    else {
        Write-Status "WARNING: WinGet is unavailable."
    }

    $WingetModule = Get-Module `
        -ListAvailable `
        -Name Microsoft.WinGet.Client |
        Select-Object -First 1

    if ($WingetModule) {
        Write-Status "WinGet PowerShell module: AVAILABLE"
    }
    else {
        Write-Status "WARNING: WinGet PowerShell module missing."
        Write-Host "Required for live update discovery:"
        Write-Host "Install-Module Microsoft.WinGet.Client -Scope CurrentUser"
    }

    try {
        $null = Invoke-RestMethod `
            -Uri "http://127.0.0.1:11434/api/tags" `
            -TimeoutSec 3

        Write-Status "Ollama: AVAILABLE"
    }
    catch {
        Write-Status "Ollama: OFFLINE - fallback available."
    }

    if ($CheckOnly) {
        Write-Status "Bootstrap check completed."
        exit 0
    }

    if (-not (Test-PortAvailable)) {
        throw "Port 8765 is already occupied. Close the existing server first."
    }

    Write-Status "Server port: AVAILABLE"

    $BrowserJob = Start-Job -ScriptBlock {
        param($Port)

        $Url = "http://127.0.0.1:$Port"

        for ($Attempt = 0; $Attempt -lt 40; $Attempt++) {
            try {
                $Result = Invoke-RestMethod `
                    -Uri "$Url/api/health" `
                    -TimeoutSec 2

                if ($Result.status -eq "ok") {
                    Start-Process $Url
                    return
                }
            }
            catch {
                # Server may still be starting.
            }

            Start-Sleep -Seconds 1
        }
    } -ArgumentList $Port

    Write-Status "Starting local application server."

    try {
        & $Runtime -m updatepilot.server
        $ServerExit = $LASTEXITCODE
    }
    finally {
        Stop-Job $BrowserJob -ErrorAction SilentlyContinue
        Remove-Job $BrowserJob -Force `
            -ErrorAction SilentlyContinue
    }

    if ($ServerExit -ne 0) {
        throw "Application server exited with code $ServerExit."
    }

    Write-Status "Application stopped."

    exit 0
}
catch {
    Write-Status ("ERROR: " + $_.Exception.Message)

    Write-Host ""
    Write-Host "Bootstrap log: $LogFile"
    Write-Host "No user database has been deleted."

    exit 1
}
