<#
.SYNOPSIS
    One-command dev launcher for Ember: API + frontend + browser.
.DESCRIPTION
    Creates the venv if missing, installs dependencies, builds the data cache
    (unless in demo mode), starts the FastAPI backend and the Vite frontend,
    and opens the browser. Ctrl+C stops both. Works in Windows PowerShell 5.1+.
.PARAMETER Demo
    Use synthetic demo data instead of GRID data. "--demo" also works.
.PARAMETER Port
    Preferred API port (default 8000). The next free port is used if it is taken.
.PARAMETER Force
    Force rebuild the data cache.
.PARAMETER NoBrowser
    Do not open the browser.
#>

[CmdletBinding(PositionalBinding = $false)]
param(
    [switch]$Demo,
    [int]$Port = 8000,
    [switch]$Force,
    [switch]$NoBrowser,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$ErrorActionPreference = "Stop"
foreach ($arg in $Rest) {
    if ($arg -eq "--demo") { $Demo = $true } else { throw "Unknown argument: $arg" }
}

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Backend = $null
$Problem = $null

function Assert-LastExit([string]$What) {
    if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE)" }
}

function Test-PortFree([int]$Candidate) {
    $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    return -not ($listeners | Where-Object { $_.Port -eq $Candidate })
}

# The command and arguments that start a Python 3.13 or later, or nothing
function Find-Python {
    # Both a missing version and the check itself end in a non-zero exit, not in a script error
    $ErrorActionPreference = "Continue"
    $candidates = @()
    if (Get-Command py -CommandType Application -ErrorAction SilentlyContinue) {
        $candidates += , @("py", "-3.13")
    }
    # WindowsApps holds the Microsoft Store alias, which opens the Store instead of running Python
    foreach ($found in @(Get-Command python -CommandType Application -All -ErrorAction SilentlyContinue)) {
        if ($found.Source -notlike "*\WindowsApps\*") { $candidates += , @($found.Source) }
    }
    foreach ($candidate in $candidates) {
        $exe = $candidate[0]
        $prefix = @($candidate | Select-Object -Skip 1)
        & $exe @prefix -c "import sys; sys.exit(sys.version_info < (3, 13))" 2>$null
        if ($LASTEXITCODE -eq 0) { return , $candidate }
    }
}

Push-Location $ProjectRoot
try {
    # --- 1. Dependencies ---
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw "Node.js 22 or later is required. Install it from https://nodejs.org and run this again."
    }
    if (-not (Test-Path $PythonExe)) {
        $Python = Find-Python
        if (-not $Python) {
            throw "Python 3.13 or later was not found (tried 'py -3.13', then 'python' on PATH, skipping the Microsoft Store alias). Install it from https://www.python.org, tick 'Add to PATH' and run this again."
        }
        $exe = $Python[0]
        $prefix = @($Python | Select-Object -Skip 1)
        Write-Host "[ember] Creating virtual environment..." -ForegroundColor Cyan
        & $exe @prefix -m venv (Join-Path $ProjectRoot ".venv")
        Assert-LastExit "Creating the virtual environment"
    }
    Write-Host "[ember] Installing Python dependencies (about a minute the first time)..." -ForegroundColor Cyan
    & $PythonExe -m pip install -q --disable-pip-version-check -e ".[dev]"
    Assert-LastExit "Installing Python dependencies"

    if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
        Write-Host "[ember] Installing frontend dependencies..." -ForegroundColor Cyan
        & npm.cmd --prefix $FrontendDir ci
        Assert-LastExit "Installing frontend dependencies"
    }

    # --- 2. Data ---
    if ($Demo) {
        $env:EMBER_DEMO = "1"
        Write-Host "[ember] DEMO mode: synthetic data" -ForegroundColor Yellow
    } else {
        $env:EMBER_DEMO = ""
        # The builder checks its own fingerprint and returns at once if nothing changed
        Write-Host "[ember] Checking data cache (the first build takes a minute)..." -ForegroundColor Cyan
        $buildArgs = @("-m", "ember_data")
        if ($Force) { $buildArgs += "--force" }
        & $PythonExe @buildArgs
        Assert-LastExit "Reading the GRID data"
        Write-Host "[ember] Checking accuracy results (measured once, about half a minute)..." -ForegroundColor Cyan
        & $PythonExe -m ember_model --backtest --patch-weight --if-missing | Out-Null
        Assert-LastExit "Measuring accuracy"
    }

    # --- 3. Backend ---
    $ApiPort = $Port
    while (-not (Test-PortFree $ApiPort)) { $ApiPort++ }
    if ($ApiPort -ne $Port) {
        Write-Host "[ember] Port $Port is in use, using $ApiPort for the API" -ForegroundColor Yellow
    }
    $env:EMBER_API_PORT = "$ApiPort"
    $uvicornArgs = "-m uvicorn backend.app:app --reload --reload-dir backend --reload-dir ember_data --reload-dir ember_model --host 127.0.0.1 --port $ApiPort"
    $Backend = Start-Process -FilePath $PythonExe -ArgumentList $uvicornArgs -NoNewWindow -PassThru

    $deadline = (Get-Date).AddSeconds(60)
    while ($true) {
        if ($Backend.HasExited) { throw "The API stopped while starting. See its output above." }
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$ApiPort/api/meta/info" | Out-Null
            break
        } catch {
            if ((Get-Date) -gt $deadline) { throw "The API did not answer within 60 seconds." }
            Start-Sleep -Milliseconds 500
        }
    }

    # --- 4. Frontend (blocks until Ctrl+C) ---
    Write-Host "[ember] API ready on port $ApiPort. Starting the frontend..." -ForegroundColor Green
    $viteArgs = @("--prefix", $FrontendDir, "run", "dev")
    if (-not $NoBrowser) { $viteArgs += @("--", "--open") }
    & npm.cmd @viteArgs
}
catch {
    $Problem = $_.Exception.Message
}
finally {
    if ($Backend -and -not $Backend.HasExited) {
        # uvicorn --reload runs a child process, so stop the whole tree
        & taskkill.exe /PID $Backend.Id /T /F | Out-Null
    }
    Pop-Location
}
if ($Problem) {
    Write-Host "[ember] $Problem" -ForegroundColor Red
    exit 1
}
