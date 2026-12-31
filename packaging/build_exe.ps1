# Reproducible PyInstaller build script for MissionGuard.exe (Windows)
# Run from the project root:
#   .\packaging\build_exe.ps1

$ErrorActionPreference = "Stop"

$pyinstaller = ".\.venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    .\.venv\Scripts\pip.exe install pyinstaller
}

& $pyinstaller `
  --noconfirm `
  --clean `
  --windowed `
  --name MissionGuard `
  --add-data "missionguard\data\global_blocklist.json;missionguard\data" `
  --add-data "extension;extension" `
  --hidden-import "native_host.native_host" `
  --hidden-import "native_host.register_host" `
  missionguard\app.py

Write-Host "Build complete: dist\MissionGuard\MissionGuard.exe"
