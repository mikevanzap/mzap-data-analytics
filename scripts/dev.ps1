# Spustí lokální MZAPDataAnalytics (SQLite seed + Python Read/Ingest API + Vite Dashboard)
# Použití: powershell -ExecutionPolicy Bypass -File scripts/dev.ps1

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = Join-Path $RepoRoot "collector\src"
$env:PATH = "C:\Program Files\nodejs;$env:PATH"

$DbFile = Join-Path $RepoRoot "data\local\analytics.db"
if (-not (Test-Path $DbFile)) {
    Write-Host "Inicializuji lokální SQLite databázi a realistická testovací data..." -ForegroundColor Cyan
    python3.11 -m mzap_collector.cli seed
}

Write-Host "Spouštím lokální API server na http://127.0.0.1:8787 ..." -ForegroundColor Green
$ApiJob = Start-Process -FilePath "python3.11" `
    -ArgumentList "-m", "mzap_collector.cli", "serve" `
    -WorkingDirectory $RepoRoot `
    -PassThru

try {
    Write-Host "Spouštím Dashboard UI na http://127.0.0.1:5173 ..." -ForegroundColor Green
    Push-Location (Join-Path $RepoRoot "dashboard")
    npm.cmd run dev
}
finally {
    Pop-Location
    if ($ApiJob -and -not $ApiJob.HasExited) {
        Stop-Process -Id $ApiJob.Id -Force -ErrorAction SilentlyContinue
    }
}
