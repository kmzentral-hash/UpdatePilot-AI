[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Runtime = Join-Path $Root ".venv\Scripts\python.exe"
$Requirements = Join-Path $Root "requirements.lock.txt"
$Marker = Join-Path $Root ".venv\requirements.sha256"
$LogFile = $null
$LocationPushed = $false

function Write-Status {
    param([string]$Message)

    Write-Host $Message
    if ($LogFile) {
        try {
            Add-Content -LiteralPath $LogFile -Value (
                "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
            )
        }
        catch {
            Write-Warning "Bootstrap log could not be written."
        }
    }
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

function Test-PythonVersion {
    param([string]$Executable)

    $ErrorActionPreference = "Continue"
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
        return $false
    }

    & $Executable -I -B -S -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 13) else 1)" `
        2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Test-Runtime {
    # These probes are local and do not write bytecode or use a pip cache.
    $ErrorActionPreference = "Continue"
    & $Runtime -I -B -c "import fastapi, uvicorn, pydantic" `
        2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        return $false
    }

    & $Runtime -I -B -m pip --isolated --disable-pip-version-check --no-cache-dir check `
        2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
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
    # Resolve the Windows system module even when a batch launcher changes PSModulePath.
    $SystemUtility = Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1'
    Import-Module -Name $SystemUtility -ErrorAction Stop

    if ($Root.StartsWith("\\")) {
        throw "Use a local project directory."
    }
    Push-Location -LiteralPath $Root
    $LocationPushed = $true

    if (-not (Test-Path -LiteralPath $Requirements -PathType Leaf)) {
        throw "requirements.lock.txt is missing."
    }
    if (-not (Test-Path -LiteralPath (Join-Path $Root "updatepilot\server.py") -PathType Leaf)) {
        throw "Application source files are missing."
    }

    $Hash = (Get-FileHash -LiteralPath $Requirements -Algorithm SHA256).Hash
    $PreviousHash = if (Test-Path -LiteralPath $Marker -PathType Leaf) {
        (Get-Content -LiteralPath $Marker -Raw).Trim()
    }
    else {
        ""
    }

    if ($CheckOnly) {
        if (-not (Test-PythonVersion -Executable $Runtime)) {
            throw "Python 3.13 environment is not ready. Start normally to prepare it, or inspect the existing .venv."
        }
        if ($PreviousHash -ne $Hash -or -not (Test-Runtime)) {
            throw "Pinned dependencies are not ready. Start normally to prepare or repair them."
        }
        Write-Status "Runtime dependencies: PASS"
        Write-Status "Bootstrap check completed (read-only; no server started)."
        exit 0
    }

    $DataDirectory = Join-Path $env:LOCALAPPDATA "UpdatePilotAI"
    $LogDirectory = Join-Path $DataDirectory "logs"
    New-Item -ItemType Directory -Force -Path $LogDirectory | Out-Null
    $LogFile = Join-Path $LogDirectory "bootstrap.log"

    Write-Host ""
    Write-Host "=========================================="
    Write-Host "  STUDIO M360"
    Write-Host "  UPDATEPILOT AI"
    Write-Host "  Local-first software update assistant"
    Write-Host "=========================================="
    Write-Host ""
    Write-Status "Bootstrap started."

    if (-not (Test-Path -LiteralPath $Runtime -PathType Leaf)) {
        Write-Status "Creating isolated Python environment."

        $Python = $null
        $Candidates = @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue)
        foreach ($Candidate in $Candidates) {
            if ($Candidate.Source -like '*\Microsoft\WindowsApps\*') {
                continue
            }
            if (Test-PythonVersion -Executable $Candidate.Source) {
                $Python = $Candidate
                break
            }
        }

        if (-not $Python) {
            throw "Install Python 3.13 from python.org and add it to PATH."
        }

        Invoke-Python -Executable $Python.Source -Arguments @("-m", "venv", ".venv")
    }

    if (-not (Test-PythonVersion -Executable $Runtime)) {
        throw "The project .venv must use Python 3.13. Inspect the existing .venv before replacing it."
    }
    if (-not (Test-Runtime) -or $PreviousHash -ne $Hash) {
        Install-Dependencies

        if (-not (Test-Runtime)) {
            throw "Dependency repair unsuccessful."
        }

        Set-Content -LiteralPath $Marker -Value $Hash -Encoding ASCII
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

    Write-Status "Starting local application server."
    $ServerArguments = @("-m", "updatepilot.server", "--adaptive-model")
    if (-not $NoBrowser) {
        $ServerArguments += "--open-browser"
    }
    $ErrorActionPreference = "Continue"
    $LASTEXITCODE = 1
    try {
        & $Runtime @ServerArguments
        $ServerExit = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = "Stop"
    }

    if ($ServerExit -ne 0) {
        Write-Status "Application server exited with code $ServerExit."
        exit $ServerExit
    }

    Write-Status "Application stopped."
    exit 0
}
catch {
    Write-Status ("ERROR: " + $_.Exception.Message)

    if ($LogFile) {
        Write-Host ""
        Write-Host "Bootstrap log: $LogFile"
    }

    exit 1
}
finally {
    if ($LocationPushed) {
        Pop-Location
    }
}
