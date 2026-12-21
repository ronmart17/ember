<#
.SYNOPSIS
    One-command dev launcher for Ember (backend part).
.DESCRIPTION
    Creates venv if missing, installs deps, builds cache (if not --demo),
    and starts the FastAPI backend with uvicorn.
.PARAMETER Demo
    Use synthetic demo data instead of GRID data.
.PARAMETER Port
    API port (default 8000).
.PARAMETER Force
    Force rebuild the data cache.
#>

param(
    [switch]$Demo,
    [int]$Port = 8000,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Push-Location $ProjectRoot
try {
    # --- 1. Virtual environment ---
    $VenvPath = Join-Path $ProjectRoot ".venv"
    if (-not (Test-Path (Join-Path $VenvPath "Scripts" "python.exe"))) {
        Write-Host "[ember] Creating virtual environment..." -ForegroundColor Cyan
        python -m venv $VenvPath
    }

    $PythonExe = Join-Path $VenvPath "Scripts" "python.exe"
    $PipExe = Join-Path $VenvPath "Scripts" "pip.exe"

    # --- 2. Install dependencies ---
    Write-Host "[ember] Installing dependencies..." -ForegroundColor Cyan
    & $PipExe install -q -e ".[dev]"

    if (-not $Demo) {
        # --- 3. Build cache ---
        $CacheDir = Join-Path $env:USERPROFILE ".ember_cache"
        $NeedsBuild = $Force -or -not (Test-Path (Join-Path $CacheDir "fingerprint.json"))

        if ($NeedsBuild) {
            Write-Host "[ember] Building data cache (this may take a few minutes)..." -ForegroundColor Cyan
            $buildArgs = @("-m", "ember_data")
            if ($Force) { $buildArgs += "--force" }
            & $PythonExe @buildArgs
            if ($LASTEXITCODE -ne 0) {
                Write-Error "Cache build failed"
                return
            }
        } else {
            Write-Host "[ember] Cache is up to date." -ForegroundColor Green
        }
    }

    # --- 4. Start backend ---
    Write-Host "[ember] Starting Ember API on port $Port..." -ForegroundColor Cyan
    $env:PYTHONPATH = $ProjectRoot
    if ($Demo) {
        $env:EMBER_DEMO = "1"
        Write-Host "[ember] Running in DEMO mode (synthetic data)" -ForegroundColor Yellow
    } else {
        $env:EMBER_DEMO = ""
    }

    & $PythonExe -m uvicorn backend.app:app --reload --port $Port --host 0.0.0.0
}
finally {
    Pop-Location
}
