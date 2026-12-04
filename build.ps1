# Clean Windows build script for RestMode V2
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "py"
}

Write-Host "==> Generating Pillow icons..." -ForegroundColor Cyan
& $Python "assets\icon_generator.py"

Write-Host "==> Running unit tests..." -ForegroundColor Cyan
& $Python -m pytest tests -v

Write-Host "==> Packaging RestMode.exe with PyInstaller..." -ForegroundColor Cyan
& $Python -m PyInstaller --noconfirm --clean RestMode.spec

Write-Host "==> Build complete: $Root\dist\RestMode.exe" -ForegroundColor Green
