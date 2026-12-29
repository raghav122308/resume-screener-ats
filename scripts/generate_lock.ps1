<#
.SYNOPSIS
    Generates a hash-pinned requirements lockfile using pip-tools (or uv).
.DESCRIPTION
    Run locally with network access when updating dependencies:
        .\scripts\generate_lock.ps1
#>

$ErrorActionPreference = "Stop"

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host "Generating hash-pinned requirements.lock via uv..." -ForegroundColor Cyan
    uv pip compile requirements.txt --generate-hashes --output-file requirements.lock
    if ($LASTEXITCODE -ne 0) {
        throw "uv pip compile failed with exit code $LASTEXITCODE"
    }
    Write-Host "Created requirements.lock" -ForegroundColor Green
} else {
    Write-Host "Generating hash-pinned requirements.lock via pip-compile..." -ForegroundColor Cyan
    python -m piptools compile requirements.txt --generate-hashes --output-file requirements.lock
    if ($LASTEXITCODE -ne 0) {
        throw "pip-compile failed. Install pip-tools (`pip install pip-tools`) or uv first."
    }
    Write-Host "Created requirements.lock" -ForegroundColor Green
}
