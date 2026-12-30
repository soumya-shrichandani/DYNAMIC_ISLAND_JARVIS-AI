$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host "  JARVIS Dynamic Island Edition - Starting..." -ForegroundColor Cyan
Write-Host "  Made by - Soumya shrichandani" -ForegroundColor Cyan
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host ""

$pyExe = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
& $pyExe main.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[ERROR] JARVIS exited with code $LASTEXITCODE." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit $LASTEXITCODE
}
